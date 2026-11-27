#pragma once
#define CPU_IS_BIG_ENDIAN 0
#define ENABLE_64_BIT_WORDS 1
#define OGG_FOUND 0
#define FLAC__HAS_OGG 0
#if defined(__x86_64__) || defined(_M_X64)
#define FLAC__HAS_X86INTRIN 1
#define WITH_AVX 1
#define FLAC__USE_AVX 1
#define HAVE_CPUID_H 1
#else
#define FLAC__HAS_X86INTRIN 0
#define FLAC__USE_AVX 0
#endif
#if defined(__aarch64__) || defined(_M_ARM64)
#define FLAC__HAS_NEONINTRIN 1
#define FLAC__HAS_A64NEONINTRIN 1
#else
#define FLAC__HAS_NEONINTRIN 0
#define FLAC__HAS_A64NEONINTRIN 0
#endif
#define HAVE_BSWAP16 1
#define HAVE_BSWAP32 1
#define HAVE_INTTYPES_H 1
#define HAVE_LROUND 1
#define HAVE_STDINT_H 1
#define HAVE_STRING_H 1
#define PACKAGE_VERSION "1.4.3"
#define WORDS_BIGENDIAN 0
#ifndef _WIN32
#define HAVE_CLOCK_GETTIME 1
#define HAVE_FSEEKO 1
#define HAVE_SYS_PARAM_H 1
#endif
#ifndef _GNU_SOURCE
#define _GNU_SOURCE 1
#endif
#ifndef _FILE_OFFSET_BITS
#define _FILE_OFFSET_BITS 64
#endif
