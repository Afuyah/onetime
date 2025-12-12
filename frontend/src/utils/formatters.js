/**
 * Format currency
 * @param {number} amount - Amount to format
 * @param {string} currency - Currency code (default: USD)
 * @returns {string} Formatted currency string
 */
export const formatCurrency = (amount, currency = 'USD') => {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: currency,
  }).format(amount);
};

/**
 * Format date
 * @param {string|Date} date - Date to format
 * @param {string} format - Date format (default: 'MMM dd, yyyy')
 * @returns {string} Formatted date string
 */
export const formatDate = (date, format = 'MMM dd, yyyy') => {
  if (!date) return '';
  const d = new Date(date);
  
  if (format === 'relative') {
    const now = new Date();
    const diffMs = now - d;
    const diffSec = Math.floor(diffMs / 1000);
    const diffMin = Math.floor(diffSec / 60);
    const diffHour = Math.floor(diffMin / 60);
    const diffDay = Math.floor(diffHour / 24);
    
    if (diffSec < 60) return 'Just now';
    if (diffMin < 60) return `${diffMin}m ago`;
    if (diffHour < 24) return `${diffHour}h ago`;
    if (diffDay < 7) return `${diffDay}d ago`;
  }
  
  return d.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: format.includes('yyyy') ? 'numeric' : undefined,
  });
};

/**
 * Truncate text with ellipsis
 * @param {string} text - Text to truncate
 * @param {number} maxLength - Maximum length before truncation
 * @returns {string} Truncated text
 */
export const truncateText = (text, maxLength = 100) => {
  if (!text) return '';
  if (text.length <= maxLength) return text;
  return text.substring(0, maxLength) + '...';
};

/**
 * Format product SKU
 * @param {string} sku - SKU to format
 * @returns {string} Formatted SKU
 */
export const formatSKU = (sku) => {
  if (!sku) return '';
  return sku.toUpperCase();
};

/**
 * Generate order status badge
 * @param {string} status - Order status
 * @returns {Object} Badge configuration
 */
export const getOrderStatusBadge = (status) => {
  const statusConfig = {
    pending: {
      color: 'bg-yellow-100 text-yellow-800',
      label: 'Pending',
      icon: '⏳',
    },
    processing: {
      color: 'bg-blue-100 text-blue-800',
      label: 'Processing',
      icon: '🔧',
    },
    shipped: {
      color: 'bg-purple-100 text-purple-800',
      label: 'Shipped',
      icon: '🚚',
    },
    delivered: {
      color: 'bg-green-100 text-green-800',
      label: 'Delivered',
      icon: '✅',
    },
    cancelled: {
      color: 'bg-red-100 text-red-800',
      label: 'Cancelled',
      icon: '❌',
    },
  };
  
  return statusConfig[status] || statusConfig.pending;
};

/**
 * Calculate discount percentage
 * @param {number} originalPrice - Original price
 * @param {number} discountPrice - Discounted price
 * @returns {number} Discount percentage
 */
export const calculateDiscount = (originalPrice, discountPrice) => {
  if (!originalPrice || !discountPrice) return 0;
  return Math.round(((originalPrice - discountPrice) / originalPrice) * 100);
};

/**
 * Format file size
 * @param {number} bytes - File size in bytes
 * @returns {string} Formatted file size
 */
export const formatFileSize = (bytes) => {
  if (bytes === 0) return '0 Bytes';
  const k = 1024;
  const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
};