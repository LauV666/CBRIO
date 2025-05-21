from setuptools import setup, Extension

module = Extension('cppfeatures',
                   sources=['features.cpp'],
                   extra_compile_args=['-std=c++11'],  # Ensure C++11 or later is used
                   language='c++')

setup(name='CppFeatures',
      version='1.0',
      description='Python wrapper for computing CNF features',
      ext_modules=[module])
