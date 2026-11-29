#pragma once

#define PACKAGE "cairo"
#define PACKAGE_VERSION "1.18.6"
#define HAVE_CONFIG_H 1

#define HAVE_STDINT_H 1
#define HAVE_INTTYPES_H 1
#define HAVE_UINT64_T 1
#define HAVE_INT64_T 1
#define SIZEOF_VOID_P __SIZEOF_POINTER__
#define SIZEOF_SIZE_T __SIZEOF_SIZE_T__

/* Use Pixman >= 0.40 glyph cache for fractional glyph positioning. */
#define HAS_PIXMAN_GLYPHS 1
#define HAS_PIXMAN_r8g8b8_sRGB 1

/* Zlib for PDF/deflate streams. */
#define HAVE_ZLIB 1

/* FreeType 2.14.x features (matching upstream meson.build). */
#define HAVE_FT_SVG_DOCUMENT 1
#define HAVE_FT_LOAD_NO_SVG 1
#define HAVE_FT_COLR_V1 1

#if !defined(__x86_64__) && !defined(_M_X64) && !defined(__i386__) && !defined(_M_IX86)
#define ATOMIC_OP_NEEDS_MEMORY_BARRIER 1
#endif

#if defined(_WIN32)
#define HAVE_FCNTL_H 1
#define HAVE_IO_H 1
#define HAVE_INTSAFE_H 1
#define HAVE_MKDIR 1
#else
#define CAIRO_HAS_PTHREAD 1
#define CAIRO_HAS_REAL_PTHREAD 1
#define HAVE_CXX11_ATOMIC_PRIMITIVES 1
#define HAVE_ALLOCA_H 1
#define HAVE_FCNTL_H 1
#define HAVE_UNISTD_H 1
#define HAVE_CLOCK_GETTIME 1
#define HAVE_CTIME_R 1
#define HAVE_GMTIME_R 1
#define HAVE_LOCALTIME_R 1
#define HAVE_NEWLOCALE 1
#define HAVE_STRNDUP 1
#define HAVE_STRTOD_L 1
#define HAVE_MKDIR 2
#if defined(__linux__)
#define HAVE_BYTESWAP_H 1
#endif
#if defined(__SIZEOF_INT128__)
#define HAVE___UINT128_T 1
#endif
#endif
