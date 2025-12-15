import React from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import api from '../services/api';
import ProductGrid from '../components/products/ProductGrid';
import { FaShippingFast, FaShieldAlt, FaHeadphones, FaTags } from 'react-icons/fa';

const Home = () => {
  const { data: featuredProducts, isLoading: isLoadingFeatured } = useQuery({
    queryKey: ['featured-products'],
    queryFn: () => api.get('/products/featured').then(res => res.data.products),
  });

  const categories = [
    { id: 1, name: 'Gaming Laptops', image: 'https://images.unsplash.com/photo-1603302576837-37561b2e2302', count: 42 },
    { id: 2, name: 'Business Desktops', image: 'https://images.unsplash.com/photo-1593640408182-31c70c8268f5', count: 28 },
    { id: 3, name: '4K Monitors', image: 'https://images.unsplash.com/photo-1544731612-de7f96afe55f', count: 35 },
    { id: 4, name: 'Gaming Accessories', image: 'https://images.unsplash.com/photo-1535223289827-42f1e9919769', count: 67 },
  ];

  const features = [
    {
      icon: <FaShippingFast size={40} />,
      title: 'Free Shipping',
      description: 'Free shipping on orders over KSh 10000'
    },
    {
      icon: <FaShieldAlt size={40} />,
      title: '1 Year Warranty',
      description: 'All products come with 1-year warranty'
    },
    {
      icon: <FaHeadphones size={40} />,
      title: '24/7 Support',
      description: 'Round-the-clock customer support'
    },
    {
      icon: <FaTags size={40} />,
      title: 'Best Prices',
      description: 'Price match guarantee'
    }
  ];

  return (
    <div className="space-y-12">
      {/* Hero Section */}
      <section className="relative bg-gradient-to-r from-blue-900 to-blue-700 text-white rounded-2xl overflow-hidden">
        <div className="absolute inset-0">
          <img
            src="https://images.unsplash.com/photo-1518709268805-4e9042af2176"
            alt="Hero background"
            className="w-full h-full object-cover opacity-20"
          />
        </div>
        <div className="relative container mx-auto px-4 py-20 md:py-32">
          <div className="max-w-2xl">
            <h1 className="text-4xl md:text-6xl font-bold mb-6">
              High-Performance <span className="text-yellow-400">Computers</span> & Accessories
            </h1>
            <p className="text-xl mb-8 text-gray-200">
              Discover the latest technology at unbeatable prices. 
              From gaming rigs to professional workstations, we have it all.
            </p>
            <div className="flex flex-wrap gap-4">
              <Link
                to="/products"
                className="bg-yellow-500 text-gray-900 px-8 py-3 rounded-lg font-bold hover:bg-yellow-600 transition text-lg"
              >
                Shop Now
              </Link>
              <Link
                to="/products?category=laptops"
                className="bg-transparent border-2 border-white text-white px-8 py-3 rounded-lg font-bold hover:bg-white hover:text-blue-900 transition text-lg"
              >
                View Laptops
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="py-8">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8">
          {features.map((feature, index) => (
            <div key={index} className="bg-white p-6 rounded-xl shadow-md text-center">
              <div className="text-blue-600 mb-4 flex justify-center">
                {feature.icon}
              </div>
              <h3 className="text-xl font-bold mb-2">{feature.title}</h3>
              <p className="text-gray-600">{feature.description}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Categories */}
      <section>
        <div className="flex items-center justify-between mb-8">
          <h2 className="text-3xl font-bold text-gray-800">Shop by Category</h2>
          <Link to="/products" className="text-blue-600 hover:text-blue-800 font-medium">
            View All →
          </Link>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {categories.map((category) => (
            <Link
              key={category.id}
              to={`/products?category=${category.name.toLowerCase().replace(' ', '-')}`}
              className="group relative overflow-hidden rounded-2xl"
            >
              <div className="aspect-square overflow-hidden">
                <img
                  src={category.image}
                  alt={category.name}
                  className="w-full h-full object-cover group-hover:scale-110 transition-transform duration-300"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-black/70 to-transparent" />
                <div className="absolute bottom-0 left-0 right-0 p-6 text-white">
                  <h3 className="text-xl font-bold mb-2">{category.name}</h3>
                  <p className="text-gray-200">{category.count} products</p>
                </div>
              </div>
            </Link>
          ))}
        </div>
      </section>

      {/* Featured Products */}
      <section>
        <div className="flex items-center justify-between mb-8">
          <h2 className="text-3xl font-bold text-gray-800">Featured Products</h2>
          <Link to="/products?sort_by=featured" className="text-blue-600 hover:text-blue-800 font-medium">
            View All →
          </Link>
        </div>
        {isLoadingFeatured ? (
          <div className="flex justify-center py-12">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
          </div>
        ) : (
          <ProductGrid products={featuredProducts || []} />
        )}
      </section>

      {/* Banner */}
      <section className="bg-gradient-to-r from-gray-900 to-gray-800 text-white rounded-2xl p-8 md:p-12">
        <div className="max-w-2xl">
          <h2 className="text-3xl md:text-4xl font-bold mb-4">
            Ready for an Upgrade?
          </h2>
          <p className="text-xl mb-8 text-gray-300">
            Trade in your old computer and get up to Ksh5000 credit toward your next purchase.
          </p>
          <Link
            to="/trade-in"
            className="inline-block bg-yellow-500 text-gray-900 px-8 py-3 rounded-lg font-bold hover:bg-yellow-600 transition text-lg"
          >
            Learn More
          </Link>
        </div>
      </section>

      {/* Testimonials */}
      <section>
        <h2 className="text-3xl font-bold text-gray-800 mb-8 text-center">
          What Our Customers Say
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          {[
            {
              name: 'Alex Johnson',
              role: 'Game Developer',
              content: 'The gaming PC I bought runs all my development tools and games flawlessly. Amazing performance!',
              rating: 5
            },
            {
              name: 'Sarah Williams',
              role: 'Graphic Designer',
              content: 'Perfect workstation for my design work. The 4K monitor is stunning and colors are accurate.',
              rating: 5
            },
            {
              name: 'Michael Chen',
              role: 'IT Manager',
              content: 'Bought 20 laptops for our team. Great bulk pricing and excellent after-sales support.',
              rating: 5
            }
          ].map((testimonial, index) => (
            <div key={index} className="bg-white p-6 rounded-xl shadow-md">
              <div className="flex items-center mb-4">
                {[...Array(testimonial.rating)].map((_, i) => (
                  <span key={i} className="text-yellow-400">★</span>
                ))}
              </div>
              <p className="text-gray-600 mb-6 italic">"{testimonial.content}"</p>
              <div>
                <p className="font-bold text-gray-800">{testimonial.name}</p>
                <p className="text-gray-500 text-sm">{testimonial.role}</p>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};

export default Home;