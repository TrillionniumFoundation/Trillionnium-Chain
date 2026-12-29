#define _GNU_SOURCE
#include <stdint.h>
#include <stddef.h>
#include <signal.h>
#include <pthread.h>
#include <stdatomic.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>
#include <errno.h>
#include <stdio.h>
static void record_observed(int, size_t, int64_t);
static void record_started(size_t);
extern int64_t __real_trnm_worker_bounded_read_exact_once_v1(int, unsigned char*, size_t);
static _Atomic uint64_t reads, positive, interrupted, requested_max;
static _Atomic int active_read, last_fd, fd_changed, close_on_exec;
static volatile sig_atomic_t signal_count;
static struct sigaction old_action;
static int installed;
int64_t __wrap_trnm_worker_bounded_read_exact_once_v1(int fd, unsigned char *buffer, size_t count) {
    int old = atomic_load(&last_fd);
    if (old >= 0 && old != fd) atomic_store(&fd_changed, 1);
    atomic_store(&last_fd, fd);
    int flags = fcntl(fd, F_GETFD);
    if (flags < 0 || !(flags & FD_CLOEXEC)) atomic_store(&close_on_exec, 0);
    atomic_fetch_add(&reads, 1);
    uint64_t max = atomic_load(&requested_max);
    if (count > max) atomic_store(&requested_max, count);
    atomic_store(&active_read, 1);
    record_started(count);
    int64_t result = __real_trnm_worker_bounded_read_exact_once_v1(fd, buffer, count);
    atomic_store(&active_read, 0);
    if (result > 0) atomic_fetch_add(&positive, (uint64_t)result);
    if (result == -EINTR) atomic_fetch_add(&interrupted, 1);
    record_observed(fd,count,result);
    return result;
}
void bounded_reset_reads(void) {
    atomic_store(&reads,0); atomic_store(&positive,0); atomic_store(&interrupted,0);
    atomic_store(&requested_max,0); atomic_store(&active_read,0); atomic_store(&last_fd,-1);
    atomic_store(&fd_changed,0); atomic_store(&close_on_exec,1); signal_count=0;
}
uint64_t bounded_read_calls(void) { return atomic_load(&reads); }
uint64_t bounded_read_positive(void) { return atomic_load(&positive); }
uint64_t bounded_read_eintr(void) { return atomic_load(&interrupted); }
uint64_t bounded_read_max(void) { return atomic_load(&requested_max); }
int bounded_read_active(void) { return atomic_load(&active_read); }
int bounded_fd_changed(void) { return atomic_load(&fd_changed); }
int bounded_cloexec(void) { return atomic_load(&close_on_exec); }
int bounded_last_fd_closed(void) {
    int fd=atomic_load(&last_fd); if(fd < 0) return -1;
    errno=0; return fcntl(fd,F_GETFD)==-1 && errno==EBADF;
}
static void handler(int signum) { (void)signum; ++signal_count; }
int bounded_signal_start(void) {
    struct sigaction action={0}; action.sa_handler=handler;
    sigemptyset(&action.sa_mask); action.sa_flags=0;
    if(sigaction(SIGUSR1,&action,&old_action)!=0)return errno;
    installed=1;return 0;
}
int bounded_signal_stop(void) {
    if(!installed)return 0;
    if(sigaction(SIGUSR1,&old_action,0)!=0)return errno;
    installed=0;return 0;
}
uint64_t bounded_thread(void) { return (uint64_t)(uintptr_t)pthread_self(); }
int bounded_signal_thread(uint64_t thread) { return pthread_kill((pthread_t)(uintptr_t)thread,SIGUSR1); }
int bounded_observed_signals(void) { return signal_count; }
int bounded_make_fifo(const char *path) { return mkfifo(path,0600)==0 ? 0 : errno; }

/* Qualification-only observers. All reads retain the real syscall return. */
#include <string.h>
#include <stdlib.h>
#include <sys/resource.h>
struct bounded_trace_row { uint64_t requested; int64_t returned; };
static struct bounded_trace_row trace_rows[4096];
static unsigned trace_count;
static _Atomic int watching;
static pthread_t watch_thread;
static _Atomic unsigned started;
static _Atomic uint64_t started_request;
static int mutate_kind, mutate_at, mutation_result;
static char mutation_path[4096], replacement_path[4096];
extern void bounded_alloc_begin(uint64_t);
extern ssize_t __real_read(int, void *, size_t);
int bounded_watch_active_on_current_thread(void) {
    return atomic_load(&watching) && pthread_equal(pthread_self(),watch_thread);
}
static void record_started(size_t count) {
    if(bounded_watch_active_on_current_thread()) {
        atomic_store(&started_request,count);atomic_fetch_add(&started,1);
    }
}
unsigned bounded_reads_started(void) { return atomic_load(&started); }
uint64_t bounded_started_request(void) { return atomic_load(&started_request); }
static void record_observed(int fd, size_t count, int64_t raw) {
    if (!bounded_watch_active_on_current_thread()) return;
    unsigned ordinal=trace_count++;
    if(ordinal<4096)trace_rows[ordinal]=(struct bounded_trace_row){count,raw};
    if(mutate_kind && trace_count==(unsigned)mutate_at && raw>0) {
        int writefd=-1;
        if(mutate_kind==1) {
            writefd=open(mutation_path,O_WRONLY|O_CLOEXEC);
            mutation_result=writefd<0 ? errno : (ftruncate(writefd,0)==0 ? 0 : errno);
        } else if(mutate_kind==2) {
            writefd=open(mutation_path,O_WRONLY|O_APPEND|O_CLOEXEC);
            const unsigned char suffix[]="append-after-real-read";
            mutation_result=writefd<0 ? errno : (write(writefd,suffix,sizeof(suffix)-1)==(ssize_t)sizeof(suffix)-1 ? 0 : errno);
        } else if(mutate_kind==3) {
            mutation_result=rename(mutation_path,replacement_path)==0 ? 0 : errno;
            if(!mutation_result) {
                writefd=open(mutation_path,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0600);
                const unsigned char fresh[]="replacement-inode";
                mutation_result=writefd<0 ? errno : (write(writefd,fresh,sizeof(fresh)-1)==(ssize_t)sizeof(fresh)-1 ? 0 : errno);
            }
        } else if(mutate_kind==4) {
            mutation_result=unlink(mutation_path)==0 ? 0 : errno;
        } else if(mutate_kind==5) {
            int flags=fcntl(fd,F_GETFL);
            mutation_result=flags<0 ? errno : (fcntl(fd,F_SETFL,flags|O_NONBLOCK)==0 ? 0 : errno);
        }
        if(writefd>=0)close(writefd);
    }
}
ssize_t __wrap_read(int fd, void *buffer, size_t count) {
    record_started(count);
    ssize_t result=__real_read(fd,buffer,count);
    int saved_errno=errno;
    record_observed(fd,count,result<0 ? -(int64_t)saved_errno : (int64_t)result);
    errno=saved_errno;
    return result;
}
int bounded_watch_start(const char *path,int kind,int at,uint64_t failure) {
    if(atomic_load(&watching))return EBUSY;
    if(strlen(path)+16>=sizeof(mutation_path))return ENAMETOOLONG;
    strcpy(mutation_path,path);
    strcpy(replacement_path,path);strcat(replacement_path,".old-inode");
    trace_count=0;mutate_kind=kind;mutate_at=at;mutation_result=-1;
    atomic_store(&started,0);atomic_store(&started_request,0);
    watch_thread=pthread_self();bounded_alloc_begin(failure);
    atomic_store(&watching,1);return 0;
}
void bounded_watch_stop(void) { atomic_store(&watching,0); }
unsigned bounded_trace_count(void) { return trace_count; }
uint64_t bounded_trace_request(unsigned n) { return n<4096 ? trace_rows[n].requested : UINT64_MAX; }
int64_t bounded_trace_return(unsigned n) { return n<4096 ? trace_rows[n].returned : INT64_MIN; }
int bounded_mutation_result(void) { return mutation_result; }
int bounded_disable_core(void) { struct rlimit r={0,0};return setrlimit(RLIMIT_CORE,&r); }
