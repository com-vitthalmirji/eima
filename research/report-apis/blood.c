#include "ledger.h"

int32_t sum_batch(const int64_t *data, size_t count, int64_t *out) {
    if (blood_thread_enter() != 0) return 2;
    int32_t status = blood_sum(data, count, out, 1);
    int32_t trap = blood_last_trap_code();
    blood_thread_leave();
    return trap ? 2 : status;
}
