import React, { createContext, useState, useContext, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../services/api';
import { useAuth } from './AuthContext';
import toast from 'react-hot-toast';

const CartContext = createContext({});

export const useCart = () => useContext(CartContext);

export const CartProvider = ({ children }) => {
  const { isAuthenticated } = useAuth();
  const queryClient = useQueryClient();
  const [cartCount, setCartCount] = useState(0);

  // Fetch cart data
  const { data: cartData, isLoading } = useQuery({
    queryKey: ['cart'],
    queryFn: () => api.get('/cart/'),
    enabled: isAuthenticated,
  });

  // Update cart count when data changes
  useEffect(() => {
    if (cartData?.data?.items) {
      const count = cartData.data.items.reduce((sum, item) => sum + item.quantity, 0);
      setCartCount(count);
    } else {
      setCartCount(0);
    }
  }, [cartData]);

  // Add to cart mutation
  const addToCartMutation = useMutation({
    mutationFn: (productId) => api.post('/cart/add', { product_id: productId }),
    onSuccess: (response) => {
      queryClient.invalidateQueries(['cart']);
      toast.success('Added to cart!');
    },
    onError: (error) => {
      toast.error(error.response?.data?.error || 'Failed to add to cart');
    }
  });

  // Update cart item mutation
  const updateCartMutation = useMutation({
    mutationFn: ({ itemId, quantity }) => 
      api.put(`/cart/update/${itemId}`, { quantity }),
    onSuccess: () => {
      queryClient.invalidateQueries(['cart']);
    },
    onError: (error) => {
      toast.error(error.response?.data?.error || 'Failed to update cart');
    }
  });

  // Remove from cart mutation
  const removeFromCartMutation = useMutation({
    mutationFn: (itemId) => api.delete(`/cart/remove/${itemId}`),
    onSuccess: () => {
      queryClient.invalidateQueries(['cart']);
      toast.success('Removed from cart');
    },
    onError: (error) => {
      toast.error(error.response?.data?.error || 'Failed to remove item');
    }
  });

  // Clear cart mutation
  const clearCartMutation = useMutation({
    mutationFn: () => api.delete('/cart/clear'),
    onSuccess: () => {
      queryClient.invalidateQueries(['cart']);
      toast.success('Cart cleared');
    },
    onError: (error) => {
      toast.error(error.response?.data?.error || 'Failed to clear cart');
    }
  });

  const addToCart = (productId, quantity = 1) => {
    if (!isAuthenticated) {
      toast.error('Please login to add items to cart');
      return;
    }
    addToCartMutation.mutate(productId);
  };

  const updateCartItem = (itemId, quantity) => {
    updateCartMutation.mutate({ itemId, quantity });
  };

  const removeFromCart = (itemId) => {
    removeFromCartMutation.mutate(itemId);
  };

  const clearCart = () => {
    clearCartMutation.mutate();
  };

  const value = {
    cart: cartData?.data || { items: [], summary: { subtotal: 0, total: 0 } },
    cartCount,
    isLoading,
    addToCart,
    updateCartItem,
    removeFromCart,
    clearCart
  };

  return (
    <CartContext.Provider value={value}>
      {children}
    </CartContext.Provider>
  );
};