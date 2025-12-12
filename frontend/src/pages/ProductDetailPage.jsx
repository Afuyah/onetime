import React, { useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import api from '../services/api';
import { useCart } from '../context/CartContext';
import { useAuth } from '../../context/AuthContext';
import { FaStar, FaHeart, FaShippingFast, FaShieldAlt, FaArrowLeft } from 'react-icons/fa';
import ProductGrid from '../components/products/ProductGrid';
import toast from 'react-hot-toast';

const ProductDetailPage = () => {
  const { id } = useParams();
  const { addToCart } = useCart();
  const { user } = useAuth();
  const [selectedImage, setSelectedImage] = useState(0);
  const [quantity, setQuantity] = useState(1);
  const [activeTab, setActiveTab] = useState('description');

  const { data: productData, isLoading } = useQuery({
    queryKey: ['product', id],
    queryFn: () => 
      api.get(`/products/${id}`).then(res => res.data),
  });

  const toggleWishlist = async () => {
    if (!user) {
      toast.error('Please login to add to wishlist');
      return;
    }
    try {
      await api.post(`/products/${id}/wishlist`);
      toast.success(
        productData.product.in_wishlist 
          ? 'Removed from wishlist' 
          : 'Added to wishlist'
      );
    } catch (error) {
      toast.error(error.response?.data?.error || 'Failed to update wishlist');
    }
  };

  const handleAddToCart = () => {
    addToCart(id, quantity);
    toast.success('Added to cart!');
  };

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (!productData?.product) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-center">
          <h2 className="text-2xl font-bold text-gray-800 mb-4">Product not found</h2>
          <Link to="/products" className="text-blue-600 hover:text-blue-800">
            ← Back to Products
          </Link>
        </div>
      </div>
    );
  }

  const product = productData.product;
  const relatedProducts = productData.related_products || [];
  const images = [product.main_image, ...(product.images || [])].filter(Boolean);
  const finalPrice = product.discount_price || product.price;
  const discount = product.discount_price 
    ? Math.round(((product.price - product.discount_price) / product.price) * 100)
    : 0;

  return (
    <div className="max-w-7xl mx-auto">
      {/* Breadcrumb */}
      <nav className="mb-8">
        <ol className="flex items-center space-x-2 text-sm text-gray-600">
          <li>
            <Link to="/" className="hover:text-blue-600">Home</Link>
          </li>
          <li>→</li>
          <li>
            <Link to="/products" className="hover:text-blue-600">Products</Link>
          </li>
          <li>→</li>
          <li>
            <Link to={`/products?category=${product.category?.id}`} className="hover:text-blue-600">
              {product.category?.name}
            </Link>
          </li>
          <li>→</li>
          <li className="text-gray-800 font-medium">{product.name}</li>
        </ol>
      </nav>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-12">
        {/* Product Images */}
        <div>
          <div className="sticky top-24">
            {/* Main Image */}
            <div className="mb-4 bg-white rounded-xl shadow-lg p-4">
              <img
                src={images[selectedImage] || '/api/placeholder/600/600'}
                alt={product.name}
                className="w-full h-auto max-h-[500px] object-contain"
              />
            </div>

            {/* Thumbnail Images */}
            {images.length > 1 && (
              <div className="flex space-x-2 overflow-x-auto py-2">
                {images.map((image, index) => (
                  <button
                    key={index}
                    onClick={() => setSelectedImage(index)}
                    className={`flex-shrink-0 w-20 h-20 rounded-lg overflow-hidden border-2 ${
                      selectedImage === index 
                        ? 'border-blue-600' 
                        : 'border-gray-200 hover:border-gray-300'
                    }`}
                  >
                    <img
                      src={image}
                      alt={`${product.name} - view ${index + 1}`}
                      className="w-full h-full object-cover"
                    />
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Product Info */}
        <div>
          <Link to="/products" className="inline-flex items-center text-blue-600 hover:text-blue-800 mb-4">
            <FaArrowLeft className="mr-2" />
            Back to Products
          </Link>

          <h1 className="text-3xl font-bold text-gray-900 mb-2">{product.name}</h1>
          
          <div className="flex items-center mb-4">
            <div className="flex items-center mr-4">
              <FaStar className="text-yellow-400" />
              <span className="ml-1 font-medium">4.8</span>
              <span className="ml-1 text-gray-500">(127 reviews)</span>
            </div>
            <span className="text-gray-500">SKU: {product.sku}</span>
          </div>

          {/* Price */}
          <div className="mb-6">
            <div className="flex items-baseline mb-2">
              <span className="text-3xl font-bold text-gray-900">
                ${finalPrice.toFixed(2)}
              </span>
              {product.discount_price && (
                <>
                  <span className="ml-3 text-xl text-gray-500 line-through">
                    ${product.price.toFixed(2)}
                  </span>
                  <span className="ml-3 bg-red-100 text-red-800 px-2 py-1 rounded text-sm font-bold">
                    -{discount}% OFF
                  </span>
                </>
              )}
            </div>
            <p className="text-green-600 font-medium">
              {product.in_stock ? 'In Stock' : 'Out of Stock'}
            </p>
          </div>

          {/* Brand & Model */}
          <div className="mb-6">
            <div className="grid grid-cols-2 gap-4 mb-4">
              <div>
                <span className="text-gray-600">Brand:</span>
                <span className="ml-2 font-medium">{product.brand}</span>
              </div>
              <div>
                <span className="text-gray-600">Model:</span>
                <span className="ml-2 font-medium">{product.model}</span>
              </div>
            </div>
          </div>

          {/* Quantity & Actions */}
          <div className="mb-8">
            <div className="flex items-center mb-4">
              <span className="mr-4 text-gray-700">Quantity:</span>
              <div className="flex items-center border rounded-lg">
                <button
                  onClick={() => setQuantity(prev => Math.max(1, prev - 1))}
                  className="px-3 py-2 text-gray-600 hover:text-gray-800"
                >
                  −
                </button>
                <span className="px-4 py-2 border-x">{quantity}</span>
                <button
                  onClick={() => setQuantity(prev => Math.min(10, prev + 1))}
                  className="px-3 py-2 text-gray-600 hover:text-gray-800"
                >
                  +
                </button>
              </div>
            </div>

            <div className="flex flex-wrap gap-3">
              <button
                onClick={handleAddToCart}
                disabled={!product.in_stock}
                className={`flex-1 py-3 px-6 rounded-lg font-bold transition ${
                  product.in_stock
                    ? 'bg-blue-600 text-white hover:bg-blue-700'
                    : 'bg-gray-300 text-gray-500 cursor-not-allowed'
                }`}
              >
                Add to Cart
              </button>
              
              <button
                onClick={toggleWishlist}
                className={`p-3 rounded-lg border flex items-center justify-center ${
                  product.in_wishlist
                    ? 'bg-red-50 border-red-200 text-red-600'
                    : 'bg-white border-gray-300 text-gray-600 hover:border-red-300 hover:text-red-500'
                }`}
              >
                <FaHeart className={product.in_wishlist ? 'fill-current' : ''} />
              </button>
            </div>
          </div>

          {/* Features */}
          <div className="grid grid-cols-2 gap-4 mb-8">
            <div className="flex items-center">
              <FaShippingFast className="text-blue-600 mr-3" />
              <div>
                <div className="font-medium">Free Shipping</div>
                <div className="text-sm text-gray-500">On orders over $299</div>
              </div>
            </div>
            <div className="flex items-center">
              <FaShieldAlt className="text-blue-600 mr-3" />
              <div>
                <div className="font-medium">1 Year Warranty</div>
                <div className="text-sm text-gray-500">Extended warranty available</div>
              </div>
            </div>
          </div>

          {/* Tabs */}
          <div className="mb-8">
            <div className="border-b">
              <nav className="flex -mb-px">
                {['description', 'specifications', 'reviews'].map((tab) => (
                  <button
                    key={tab}
                    onClick={() => setActiveTab(tab)}
                    className={`py-3 px-6 font-medium border-b-2 ${
                      activeTab === tab
                        ? 'border-blue-600 text-blue-600'
                        : 'border-transparent text-gray-500 hover:text-gray-700'
                    }`}
                  >
                    {tab.charAt(0).toUpperCase() + tab.slice(1)}
                  </button>
                ))}
              </nav>
            </div>

            <div className="py-6">
              {activeTab === 'description' && (
                <div className="prose max-w-none">
                  <p className="text-gray-700">{product.description}</p>
                </div>
              )}
              
              {activeTab === 'specifications' && (
                <div className="space-y-4">
                  {product.specifications && Object.entries(product.specifications).map(([key, value]) => (
                    <div key={key} className="flex py-2 border-b">
                      <div className="w-1/3 font-medium text-gray-700 capitalize">
                        {key.replace(/_/g, ' ')}
                      </div>
                      <div className="w-2/3 text-gray-600">{value}</div>
                    </div>
                  ))}
                </div>
              )}
              
              {activeTab === 'reviews' && (
                <div>
                  <p className="text-gray-500">No reviews yet. Be the first to review this product!</p>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Related Products */}
      {relatedProducts.length > 0 && (
        <div className="mt-16 pt-8 border-t">
          <h2 className="text-2xl font-bold text-gray-800 mb-6">Related Products</h2>
          <ProductGrid products={relatedProducts} />
        </div>
      )}
    </div>
  );
};

export default ProductDetailPage;