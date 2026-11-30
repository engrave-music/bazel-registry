#pragma once

#define PACKAGE "pixman"

#if defined(_WIN32)
#define TLS __declspec(thread)
#define SIZEOF_LONG 4
#else
#define TLS __thread
#define HAVE_PTHREADS 1
#define SIZEOF_LONG __SIZEOF_LONG__
#endif

#if defined(__GNUC__) || defined(__clang__)
#define HAVE_BUILTIN_CLZ 1
#define HAVE_GCC_VECTOR_EXTENSIONS 1
#if !defined(_WIN32)
#define TOOLCHAIN_SUPPORTS_ATTRIBUTE_CONSTRUCTOR 1
#define TOOLCHAIN_SUPPORTS_ATTRIBUTE_DESTRUCTOR 1
#endif
#endif

#if defined(__x86_64__) || defined(_M_X64)
#define USE_SSE2 1
#define USE_SSSE3 1
#endif
