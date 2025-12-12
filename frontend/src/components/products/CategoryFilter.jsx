import React from 'react';
import { useQuery } from '@tanstack/react-query';
import api from '../../services/api';

const CategoryFilter = ({ selectedCategory, onCategoryChange }) => {
  const { data: categories, isLoading } = useQuery({
    queryKey: ['categories'],
    queryFn: () => 
      api.get('/products/categories').then(res => res.data.categories),
  });

  if (isLoading) {
    return (
      <div className="space-y-2">
        {[...Array(5)].map((_, i) => (
          <div key={i} className="h-8 bg-gray-200 rounded animate-pulse"></div>
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <h3 className="font-medium text-gray-700">Categories</h3>
      <div className="space-y-1">
        <button
          onClick={() => onCategoryChange('')}
          className={`w-full text-left px-3 py-2 rounded-md text-sm ${
            selectedCategory === ''
              ? 'bg-blue-100 text-blue-700'
              : 'text-gray-600 hover:bg-gray-100'
          }`}
        >
          All Categories
        </button>
        
        {categories?.map((category) => (
          <button
            key={category.id}
            onClick={() => onCategoryChange(category.id)}
            className={`w-full text-left px-3 py-2 rounded-md text-sm flex justify-between items-center ${
              selectedCategory === category.id.toString()
                ? 'bg-blue-100 text-blue-700'
                : 'text-gray-600 hover:bg-gray-100'
            }`}
          >
            <span>{category.name}</span>
            <span className="text-xs bg-gray-200 px-2 py-1 rounded-full">
              {category.product_count || 0}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
};

export default CategoryFilter;