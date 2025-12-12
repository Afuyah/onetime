import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { FaSearch, FaTimes } from 'react-icons/fa';
import { useQuery } from '@tanstack/react-query';
import api from '../../services/api';

const SearchBar = ({ onClose }) => {
  const [query, setQuery] = useState('');
  const [isDropdownOpen, setIsDropdownOpen] = useState(false);
  const navigate = useNavigate();
  const searchRef = useRef(null);
  const dropdownRef = useRef(null);

  const { data: searchResults, isLoading } = useQuery({
    queryKey: ['search', query],
    queryFn: () => 
      api.get('/products/', { 
        params: { search: query, per_page: 5 } 
      }).then(res => res.data.products),
    enabled: query.length >= 2,
  });

  useEffect(() => {
    const handleClickOutside = (event) => {
      if (searchRef.current && !searchRef.current.contains(event.target)) {
        setIsDropdownOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleSearch = (e) => {
    e.preventDefault();
    if (query.trim()) {
      navigate(`/products?search=${encodeURIComponent(query.trim())}`);
      setQuery('');
      setIsDropdownOpen(false);
      onClose?.();
    }
  };

  const handleResultClick = (product) => {
    navigate(`/products/${product.id}`);
    setQuery('');
    setIsDropdownOpen(false);
    onClose?.();
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Escape') {
      onClose?.();
    }
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 z-50 flex items-start justify-center pt-20 px-4">
      <div 
        ref={searchRef}
        className="bg-white rounded-lg shadow-xl w-full max-w-2xl"
      >
        <form onSubmit={handleSearch} className="relative">
          <div className="flex items-center px-4 py-4">
            <FaSearch className="text-gray-400 mr-3" size={20} />
            <input
              type="text"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setIsDropdownOpen(true);
              }}
              onKeyDown={handleKeyDown}
              placeholder="Search for computers, accessories, brands..."
              className="flex-1 text-lg outline-none"
              autoFocus
            />
            <button
              type="button"
              onClick={onClose}
              className="ml-4 text-gray-500 hover:text-gray-700"
            >
              <FaTimes size={24} />
            </button>
          </div>

          {/* Search Results Dropdown */}
          {isDropdownOpen && query.length >= 2 && (
            <div 
              ref={dropdownRef}
              className="absolute top-full left-0 right-0 bg-white border-t border-gray-200 rounded-b-lg shadow-lg max-h-96 overflow-y-auto z-10"
            >
              {isLoading ? (
                <div className="p-4 text-center">
                  <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-blue-600 mx-auto"></div>
                </div>
              ) : searchResults?.length > 0 ? (
                <>
                  {searchResults.map((product) => (
                    <button
                      key={product.id}
                      onClick={() => handleResultClick(product)}
                      className="w-full text-left px-4 py-3 hover:bg-gray-50 flex items-center gap-4 border-b border-gray-100"
                    >
                      <img
                        src={product.main_image || '/api/placeholder/50/50'}
                        alt={product.name}
                        className="w-12 h-12 object-cover rounded"
                      />
                      <div className="flex-1">
                        <div className="font-medium text-gray-800">{product.name}</div>
                        <div className="text-sm text-gray-600">
                          ${(product.discount_price || product.price).toFixed(2)}
                          {product.discount_price && (
                            <span className="ml-2 line-through text-gray-400">
                              ${product.price.toFixed(2)}
                            </span>
                          )}
                        </div>
                      </div>
                    </button>
                  ))}
                  <button
                    onClick={handleSearch}
                    className="w-full text-left px-4 py-3 bg-gray-50 hover:bg-gray-100 text-blue-600 font-medium"
                  >
                    View all results for "{query}"
                  </button>
                </>
              ) : query.length >= 2 ? (
                <div className="p-4 text-center text-gray-500">
                  No products found for "{query}"
                </div>
              ) : null}
            </div>
          )}
        </form>

        {/* Popular Searches */}
        <div className="px-4 py-4 border-t border-gray-200">
          <h3 className="text-sm font-medium text-gray-500 mb-2">Popular Searches</h3>
          <div className="flex flex-wrap gap-2">
            {['Gaming Laptop', 'Mechanical Keyboard', '4K Monitor', 'Gaming Mouse', 'Desktop PC'].map((term) => (
              <button
                key={term}
                onClick={() => {
                  setQuery(term);
                  setIsDropdownOpen(true);
                }}
                className="px-3 py-1 bg-gray-100 hover:bg-gray-200 rounded-full text-sm"
              >
                {term}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default SearchBar;