#include <stddef.h>
#include <stdio.h>
#include <sys/resource.h>
#include <sys/time.h>
int main(void) {
    printf("{\"c_int_bytes\":%zu,\"c_long_bytes\":%zu,\"pointer_bytes\":%zu,"
           "\"timeval_bytes\":%zu,\"rusage_bytes\":%zu,"
           "\"timeval_offsets\":{\"tv_sec\":%zu,\"tv_usec\":%zu},"
           "\"rusage_offsets\":{", sizeof(int), sizeof(long), sizeof(void *),
           sizeof(struct timeval), sizeof(struct rusage),
           offsetof(struct timeval, tv_sec), offsetof(struct timeval, tv_usec));
#define FIELD(name, separator) printf(separator "\"" #name "\":%zu", offsetof(struct rusage, name))
    FIELD(ru_utime, ""); FIELD(ru_stime, ","); FIELD(ru_maxrss, ",");
    FIELD(ru_ixrss, ","); FIELD(ru_idrss, ","); FIELD(ru_isrss, ",");
    FIELD(ru_minflt, ","); FIELD(ru_majflt, ","); FIELD(ru_nswap, ",");
    FIELD(ru_inblock, ","); FIELD(ru_oublock, ","); FIELD(ru_msgsnd, ",");
    FIELD(ru_msgrcv, ","); FIELD(ru_nsignals, ","); FIELD(ru_nvcsw, ","); FIELD(ru_nivcsw, ",");
    puts("}}");
    return 0;
}
