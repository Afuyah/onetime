import React from 'react';
import { Link } from 'react-router-dom';
import { FaStar, FaHeart, FaShoppingCart } from 'react-icons/fa';
import { useCart } from '../../context/CartContext';
import { useAuth } from '../../context/AuthContext';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../../services/api';
import toast from 'react-hot-toast';

const ProductCard = ({ product }) => {
  const { addToCart } = useCart();
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const toggleWishlistMutation = useMutation({
    mutationFn: () => api.post(`/products/${product.id}/wishlist`),
    onSuccess: () => {
      queryClient.invalidateQueries(['wishlist']);
      toast.success(
        product.in_wishlist 
          ? 'Removed from wishlist' 
          : 'Added to wishlist'
      );
    },
    onError: (error) => {
      toast.error(error.response?.data?.error || 'Failed to update wishlist');
    }
  });

  const finalPrice = product.discount_price || product.price;
  const discount = product.discount_price 
    ? Math.round(((product.price - product.discount_price) / product.price) * 100)
    : 0;

  const handleAddToCart = () => {
    addToCart(product.id);
  };

  const handleWishlistToggle = (e) => {
    e.preventDefault();
    if (!user) {
      toast.error('Please login to add to wishlist');
      return;
    }
    toggleWishlistMutation.mutate();
  };

  return (
    <div className="bg-white rounded-lg shadow-md overflow-hidden hover:shadow-xl transition-shadow duration-300">
      {/* Product Image */}
      <Link to={`/products/${product.id}`}>
        <div className="relative h-48 overflow-hidden">
          <img
            src={product.main_image || '/api/placeholder/300/300'}
            alt={product.name}
            className="w-full h-full object-cover hover:scale-105 transition-transform duration-300"
          />
          {discount > 0 && (
            <span className="absolute top-2 left-2 bg-red-500 text-white text-sm font-bold px-2 py-1 rounded">
              -{discount}%
            </span>
          )}
          {!product.in_stock && (
            <div className="absolute inset-0 bg-black bg-opacity-50 flex items-center justify-center">
              <span className="text-white font-bold text-lg">Out of Stock</span>
            </div>
          )}
        </div>
      </Link>

      {/* Product Info */}
      <div className="p-4">
        <Link to={`/products/${product.id}`}>
          <h3 className="text-lg font-semibold text-gray-800 hover:text-blue-600 transition line-clamp-2">
            {product.name}
          </h3>
        </Link>
        
        <div className="mt-2 flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <span className="text-2xl font-bold text-gray-900">
              ${finalPrice.toFixed(2)}
            </span>
            {product.discount_price && (
              <span className="text-sm text-gray-500 line-through">
                ${product.price.toFixed(2)}
              </span>
            )}
          </div>
          <div className="flex items-center">
            <FaStar className="text-yellow-400" />
            <span className="ml-1 text-sm text-gray-600">4.5</span>
          </div>
        </div>

        <p className="mt-2 text-sm text-gray-600 line-clamp-2">
          {product.brand} • {product.model}
        </p>

        {/* Actions */}
        <div className="mt-4 flex items-center justify-between">
          <button
            onClick={handleAddToCart}
            disabled={!product.in_stock}
            className={`flex-1 mr-2 py-2 px-4 rounded-md font-medium transition ${
              product.in_stock
                ? 'bg-blue-600 text-white hover:bg-blue-700'
                : 'bg-gray-300 text-gray-500 cursor-not-allowed'
            }`}
          >
            <FaShoppingCart className="inline mr-2" />
            Add to Cart
          </button>
          <button
            onClick={handleWishlistToggle}
            disabled={toggleWishlistMutation.isLoading}
            className={`p-2 rounded-full border ${
              product.in_wishlist
                ? 'bg-red-50 border-red-200 text-red-500'
                : 'bg-gray-50 border-gray-200 text-gray-500 hover:text-red-500'
            }`}
          >
            <FaHeart className={product.in_wishlist ? 'fill-current' : ''} />
          </button>
        </div>
      </div>
    </div>
  );
};

export default ProductCard;