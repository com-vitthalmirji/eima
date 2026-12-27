#include <jni.h>
#include <stdint.h>
#include <stdlib.h>

extern int32_t sum_batch(const int64_t *, size_t, int64_t *);

static void fail(JNIEnv *env, const char *name) {
    jclass cls = (*env)->FindClass(env, name);
    if (cls) (*env)->ThrowNew(env, cls, "sum batch");
}

JNIEXPORT jlong JNICALL Java_Ledger_sum(JNIEnv *env, jobject self, jlongArray input) {
    (void)self;
    if (!input) {
        fail(env, "java/lang/NullPointerException");
        return 0;
    }
    jsize n = (*env)->GetArrayLength(env, input);
    if (!n) return 0;
    _Static_assert(sizeof(size_t) == 8 && sizeof(jlong) == 8, "64-bit host required");
    jlong *copy = malloc((size_t)n * sizeof(*copy));
    if (!copy) {
        fail(env, "java/lang/OutOfMemoryError");
        return 0;
    }
    (*env)->GetLongArrayRegion(env, input, 0, n, copy);
    if ((*env)->ExceptionCheck(env)) {
        free(copy);
        return 0;
    }
    int64_t result = 0;
    int32_t status = sum_batch((const int64_t *)copy, (size_t)n, &result);
    free(copy);
    if (status == 1) fail(env, "java/lang/ArithmeticException");
    else if (status) fail(env, "java/lang/IllegalStateException");
    return result;
}
