/* A stand-in for the C library's <string.h> (S3-22).
 *
 * Outside every layer root, as a toolchain's own headers are, so the functions declared
 * here are no functions of the project: a call to one has no body to look at, and its
 * declaration says what it writes -- memset's and memcpy's destination, a non-const
 * pointer; not memcpy's source, a pointer to const. Layer1/Direction/CallWrites.cpp
 * includes it by a relative path, so no -I is needed; __SIZE_TYPE__ is size_t as the
 * compiler defines it, so no other header is needed either.
 */
#ifndef EXT_MEM_H
#define EXT_MEM_H

#ifdef __cplusplus
extern "C" {
#endif

void *memset(void *dest, int c, __SIZE_TYPE__ n);
void *memcpy(void *dest, const void *src, __SIZE_TYPE__ n);

#ifdef __cplusplus
}
#endif

#endif /* EXT_MEM_H */
