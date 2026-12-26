/**
 * Network Utility Modülü
 * 
 * Network hatalarında retry mekanizması ve hata yönetimi için yardımcı fonksiyonlar.
 */

// constants.js yüklenmezse fallback değerler
if (!window.NETWORK_CONSTANTS) {
  window.NETWORK_CONSTANTS = {
    API_RETRY_MAX: 3,
    API_RETRY_DELAY_BASE: 1000,
    API_RETRY_BACKOFF: 2,
    SSE_RETRY_MAX: 3,
    SSE_RETRY_DELAY_BASE: 1000,
    SSE_RETRY_DELAY_MAX: 8000,
    SSE_RETRY_BACKOFF: 2,
    UPDATE_INTERVAL: 1000,
    TIMER_UPDATE_INTERVAL: 1000
  };
}

/**
 * Network hatası durumunda otomatik retry yapan fetch wrapper
 * 
 * @param {string} url - İstek URL'i
 * @param {Object} options - Fetch options
 * @param {number} maxRetries - Maksimum deneme sayısı (varsayılan: 3)
 * @param {number} delay - İlk deneme arası gecikme (ms, varsayılan: 1000)
 * @param {number} backoff - Her denemede gecikmeyi artırma çarpanı (varsayılan: 2)
 * @returns {Promise<Response>}
 */
async function fetchWithRetry(url, options = {}, maxRetries = 3, delay = 1000, backoff = 2) {
  let retryDelay = delay;
  let lastError = null;
  
  for (let attempt = 0; attempt < maxRetries; attempt++) {
    try {
      const response = await fetch(url, options);
      
      // 5xx sunucu hataları için retry yap
      if (response.status >= 500 && attempt < maxRetries - 1) {
        throw new Error(`Server error: ${response.status}`);
      }
      
      return response;
    } catch (error) {
      lastError = error;
      
      // Son deneme değilse bekle ve tekrar dene
      if (attempt < maxRetries - 1) {
        await new Promise(resolve => setTimeout(resolve, retryDelay));
        retryDelay *= backoff;
      }
    }
  }
  
  // Tüm denemeler başarısız oldu
  throw lastError || new Error("Network request failed");
}

/**
 * API çağrısı yapar ve JSON response döner (retry ile)
 * 
 * @param {string} url - API endpoint URL'i
 * @param {Object} options - Fetch options
 * @param {number} maxRetries - Maksimum deneme sayısı
 * @returns {Promise<Object>} JSON response
 */
async function apiCall(url, options = {}, maxRetries = window.NETWORK_CONSTANTS?.API_RETRY_MAX || 3) {
  try {
    console.log(`apiCall: ${options.method || "GET"} ${url}`);
    const response = await fetchWithRetry(url, options, maxRetries);
    
    console.log(`apiCall: Response status ${response.status} for ${url}`);
    
    // 401 Unauthorized - Giriş sayfasına yönlendir
    if (response.status === 401) {
      console.warn(`apiCall: 401 Unauthorized for ${url} - Login sayfasına yönlendiriliyor`);
      // Sadece JSON response bekleniyorsa yönlendir (HTML response'lar için değil)
      const contentType = response.headers.get("content-type");
      // Hakem tabletinde kaydedilmemiş giriş varsa sayfada kalınır: nedeni uyarı şeridinde yazar,
      // turnuva düzeltilince giriş kendiliğinden kaydedilir (referee_panel_scoring.js).
      const keepPage = typeof hasUnsavedRefEdits === "function" && hasUnsavedRefEdits();
      if (!keepPage && contentType && contentType.includes("application/json")) {
        window.location.href = "/login";
      }
      const authError = new Error("Unauthorized");
      authError.status = 401;
      throw authError;
    }
    
    // 403 Forbidden - Yetki hatası
    if (response.status === 403) {
      const error = await response.json().catch(() => ({}));
      console.warn(`apiCall: 403 Forbidden for ${url}:`, error);
      throw new Error(error.error || "Bu işlem için yetkiniz yok");
    }
    
    // JSON response'u parse et
    if (response.ok) {
      const jsonData = await response.json();
      console.log(`apiCall: Success for ${url}:`, jsonData);
      return jsonData;
    } else {
      const error = await response.json().catch(() => ({}));
      console.error(`apiCall: Error response for ${url} (${response.status}):`, error);
      const httpError = new Error(error.error || `HTTP ${response.status}: ${response.statusText}`);
      httpError.status = response.status;
      throw httpError;
    }
  } catch (error) {
    console.error(`API call error (${url}):`, error);
    // Network hatası mı yoksa HTTP hatası mı kontrol et
    if (error.message && !error.message.includes("HTTP")) {
      console.error(`apiCall: Network error for ${url} - Bağlantı hatası olabilir`);
    }
    throw error;
  }
}

/**
 * POST isteği yapar (retry ile)
 * 
 * @param {string} url - API endpoint URL'i
 * @param {Object} data - Request body (JSON)
 * @param {Object} headers - Ekstra headers
 * @returns {Promise<Object>} JSON response
 */
async function apiPost(url, data, headers = {}) {
  return apiCall(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...headers
    },
    body: JSON.stringify(data)
  });
}

/**
 * GET isteği yapar (retry ile)
 * 
 * @param {string} url - API endpoint URL'i
 * @param {Object} params - URL parametreleri
 * @returns {Promise<Object>} JSON response
 */
async function apiGet(url, params = {}) {
  if (Object.keys(params).length > 0) {
    const queryString = new URLSearchParams(params).toString();
    url += (url.includes("?") ? "&" : "?") + queryString;
  }
  
  return apiCall(url, {
    method: "GET"
  });
}

/**
 * DELETE isteği yapar (retry ile)
 * 
 * @param {string} url - API endpoint URL'i
 * @returns {Promise<Object>} JSON response
 */
async function apiDelete(url) {
  return apiCall(url, {
    method: "DELETE"
  });
}
