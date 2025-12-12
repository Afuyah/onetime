import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useCart } from '../context/CartContext';
import { useAuth } from '../context/AuthContext';
import { useMutation } from '@tanstack/react-query';
import api from '../services/api';
import toast from 'react-hot-toast';

// Form validation schemas
const addressSchema = z.object({
  full_name: z.string().min(2, 'Full name is required'),
  street_address: z.string().min(5, 'Street address is required'),
  city: z.string().min(2, 'City is required'),
  state: z.string().min(2, 'State is required'),
  postal_code: z.string().min(3, 'Postal code is required'),
  country: z.string().min(2, 'Country is required'),
  phone: z.string().min(10, 'Valid phone number is required'),
});

const checkoutSchema = z.object({
  shipping_address: addressSchema,
  billing_address: addressSchema,
  shipping_method: z.enum(['standard', 'express', 'overnight']),
  payment_method: z.enum(['card', 'paypal']),
  same_as_shipping: z.boolean().optional(),
});

const Checkout = () => {
  const navigate = useNavigate();
  const { cart } = useCart();
  const { user } = useAuth();
  const [sameAsShipping, setSameAsShipping] = useState(true);

  const { register, handleSubmit, watch, formState: { errors } } = useForm({
    resolver: zodResolver(checkoutSchema),
    defaultValues: {
      shipping_method: 'standard',
      payment_method: 'card',
      same_as_shipping: true,
      shipping_address: {
        full_name: `${user?.first_name || ''} ${user?.last_name || ''}`.trim(),
      },
    }
  });

  const checkoutMutation = useMutation({
    mutationFn: (data) => api.post('/orders/checkout', data),
    onSuccess: (response) => {
      toast.success('Order placed successfully!');
      navigate(`/orders/${response.data.order.id}`);
    },
    onError: (error) => {
      toast.error(error.response?.data?.error || 'Checkout failed');
    }
  });

  const onSubmit = async (data) => {
    if (data.same_as_shipping) {
      data.billing_address = data.shipping_address;
    }
    
    checkoutMutation.mutate(data);
  };

  if (!cart.items || cart.items.length === 0) {
    return (
      <div className="text-center py-12">
        <h2 className="text-2xl font-bold text-gray-800 mb-4">Your cart is empty</h2>
        <button
          onClick={() => navigate('/products')}
          className="bg-blue-600 text-white px-6 py-3 rounded-lg hover:bg-blue-700 transition"
        >
          Continue Shopping
        </button>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto">
      <h1 className="text-3xl font-bold text-gray-800 mb-8">Checkout</h1>
      
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left column - Forms */}
        <div className="lg:col-span-2">
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-8">
            {/* Shipping Address */}
            <div className="bg-white rounded-lg shadow-md p-6">
              <h2 className="text-xl font-semibold text-gray-800 mb-4">Shipping Address</h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="col-span-2">
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Full Name
                  </label>
                  <input
                    {...register('shipping_address.full_name')}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                  {errors.shipping_address?.full_name && (
                    <p className="text-red-500 text-sm mt-1">
                      {errors.shipping_address.full_name.message}
                    </p>
                  )}
                </div>
                
                <div className="col-span-2">
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Street Address
                  </label>
                  <input
                    {...register('shipping_address.street_address')}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                  {errors.shipping_address?.street_address && (
                    <p className="text-red-500 text-sm mt-1">
                      {errors.shipping_address.street_address.message}
                    </p>
                  )}
                </div>
                
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    City
                  </label>
                  <input
                    {...register('shipping_address.city')}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                  {errors.shipping_address?.city && (
                    <p className="text-red-500 text-sm mt-1">
                      {errors.shipping_address.city.message}
                    </p>
                  )}
                </div>
                
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    State
                  </label>
                  <input
                    {...register('shipping_address.state')}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                  {errors.shipping_address?.state && (
                    <p className="text-red-500 text-sm mt-1">
                      {errors.shipping_address.state.message}
                    </p>
                  )}
                </div>
                
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Postal Code
                  </label>
                  <input
                    {...register('shipping_address.postal_code')}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                  {errors.shipping_address?.postal_code && (
                    <p className="text-red-500 text-sm mt-1">
                      {errors.shipping_address.postal_code.message}
                    </p>
                  )}
                </div>
                
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Country
                  </label>
                  <input
                    {...register('shipping_address.country')}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                  {errors.shipping_address?.country && (
                    <p className="text-red-500 text-sm mt-1">
                      {errors.shipping_address.country.message}
                    </p>
                  )}
                </div>
                
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Phone
                  </label>
                  <input
                    {...register('shipping_address.phone')}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                  {errors.shipping_address?.phone && (
                    <p className="text-red-500 text-sm mt-1">
                      {errors.shipping_address.phone.message}
                    </p>
                  )}
                </div>
              </div>
            </div>

            {/* Billing Address */}
            <div className="bg-white rounded-lg shadow-md p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-xl font-semibold text-gray-800">Billing Address</h2>
                <label className="flex items-center">
                  <input
                    type="checkbox"
                    checked={sameAsShipping}
                    onChange={(e) => setSameAsShipping(e.target.checked)}
                    className="mr-2"
                  />
                  <span className="text-sm">Same as shipping address</span>
                </label>
              </div>
              
              {!sameAsShipping && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {/* Similar fields as shipping address */}
                  {/* Add billing address fields here */}
                </div>
              )}
            </div>

            {/* Shipping Method */}
            <div className="bg-white rounded-lg shadow-md p-6">
              <h2 className="text-xl font-semibold text-gray-800 mb-4">Shipping Method</h2>
              <div className="space-y-3">
                {['standard', 'express', 'overnight'].map((method) => (
                  <label key={method} className="flex items-center p-3 border rounded-md hover:bg-gray-50 cursor-pointer">
                    <input
                      type="radio"
                      value={method}
                      {...register('shipping_method')}
                      className="mr-3"
                    />
                    <div className="flex-1">
                      <div className="font-medium capitalize">{method} Shipping</div>
                      <div className="text-sm text-gray-600">
                        {method === 'standard' && '5-7 business days • $5.99'}
                        {method === 'express' && '2-3 business days • $12.99'}
                        {method === 'overnight' && 'Next business day • $24.99'}
                      </div>
                    </div>
                  </label>
                ))}
              </div>
            </div>

            {/* Payment Method */}
            <div className="bg-white rounded-lg shadow-md p-6">
              <h2 className="text-xl font-semibold text-gray-800 mb-4">Payment Method</h2>
              <div className="space-y-3">
                {['card', 'paypal'].map((method) => (
                  <label key={method} className="flex items-center p-3 border rounded-md hover:bg-gray-50 cursor-pointer">
                    <input
                      type="radio"
                      value={method}
                      {...register('payment_method')}
                      className="mr-3"
                    />
                    <div className="font-medium capitalize">{method}</div>
                  </label>
                ))}
              </div>
            </div>
          </form>
        </div>

        {/* Right column - Order Summary */}
        <div className="lg:col-span-1">
          <div className="bg-white rounded-lg shadow-md p-6 sticky top-24">
            <h2 className="text-xl font-semibold text-gray-800 mb-4">Order Summary</h2>
            
            {/* Order Items */}
            <div className="space-y-4 mb-6">
              {cart.items.map((item) => (
                <div key={item.id} className="flex items-center space-x-4">
                  <img
                    src={item.main_image || '/api/placeholder/100/100'}
                    alt={item.name}
                    className="w-16 h-16 object-cover rounded"
                  />
                  <div className="flex-1">
                    <h3 className="font-medium text-gray-800">{item.name}</h3>
                    <p className="text-sm text-gray-600">Qty: {item.quantity}</p>
                  </div>
                  <div className="text-right">
                    <p className="font-medium">${item.subtotal.toFixed(2)}</p>
                  </div>
                </div>
              ))}
            </div>
            
            {/* Order Totals */}
            <div className="border-t pt-4 space-y-2">
              <div className="flex justify-between">
                <span className="text-gray-600">Subtotal</span>
                <span className="font-medium">${cart.summary.subtotal.toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Shipping</span>
                <span className="font-medium">${cart.summary.shipping.toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Tax</span>
                <span className="font-medium">${cart.summary.tax.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-lg font-bold border-t pt-2">
                <span>Total</span>
                <span>${cart.summary.total.toFixed(2)}</span>
              </div>
            </div>
            
            {/* Place Order Button */}
            <button
              onClick={handleSubmit(onSubmit)}
              disabled={checkoutMutation.isLoading}
              className="w-full mt-6 bg-blue-600 text-white py-3 rounded-lg font-medium hover:bg-blue-700 transition disabled:opacity-50"
            >
              {checkoutMutation.isLoading ? 'Processing...' : 'Place Order'}
            </button>
            
            <p className="text-xs text-gray-500 mt-4 text-center">
              By placing your order, you agree to our Terms of Service and Privacy Policy
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Checkout;