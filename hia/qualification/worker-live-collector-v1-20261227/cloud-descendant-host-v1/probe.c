#define _GNU_SOURCE
#include <sys/types.h>
#include <sys/wait.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <poll.h>
#include <pthread.h>
#include <dirent.h>
#include <signal.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

static long long now_ns(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (long long)t.tv_sec * 1000000000LL + t.tv_nsec;
}
static void quoted(const char *s) {
    putchar('"');
    for (const unsigned char *p=(const unsigned char *)s; *p; ++p) {
        if (*p=='"' || *p=='\\') {putchar('\\'); putchar(*p);}
        else if (*p < 32 || *p > 126) printf("\\u%04x", *p);
        else putchar(*p);
    }
    putchar('"');
}
static void proc_file(const char *path) {
    char buffer[16385];
    errno=0; int fd=open(path,O_RDONLY|O_CLOEXEC); int e=errno;
    ssize_t n=-1;
    if (fd>=0) {errno=0; n=read(fd,buffer,sizeof(buffer)-1);e=errno;close(fd);}
    printf("{\"path\":");quoted(path);
    printf(",\"errno\":%d,\"bytes\":%zd,\"value\":",e,n);
    if (n>=0) {buffer[n]=0;quoted(buffer);} else printf("null");
    putchar('}');
}
static void snapshot(const char *phase, pid_t leader, pid_t adopted) {
    char path[512];
    printf("{\"event\":\"proc_snapshot\",\"phase\":");quoted(phase);
    printf(",\"monotonic_ns\":%lld,\"owner\":%d,\"tid\":%ld,\"leader\":",now_ns(),getpid(),syscall(SYS_gettid));
    snprintf(path,sizeof(path),"/proc/%d/stat",leader);proc_file(path);
    printf(",\"adopted\":");
    if (adopted>0) {snprintf(path,sizeof(path),"/proc/%d/stat",adopted);proc_file(path);} else printf("null");
    printf(",\"task_children\":[");
    errno=0;DIR *d=opendir("/proc/self/task");int directory_errno=errno;int count=0;
    if (d) {
        struct dirent *entry;
        while ((entry=readdir(d))) {
            if (entry->d_name[0]=='.') continue;
            if (count++) putchar(',');
            snprintf(path,sizeof(path),"/proc/self/task/%s/children",entry->d_name);
            proc_file(path);
        }
        closedir(d);
    }
    printf("],\"directory_errno\":%d}\n",directory_errno);fflush(stdout);
}
static int observation(const char *phase, const char *api, int kind, int id, int options) {
    siginfo_t info;
    memset(&info,0,sizeof(info));
    errno=0;
    long rc=strcmp(api,"raw-syscall")==0 ? syscall(SYS_waitid,kind,id,&info,options,NULL) : waitid((idtype_t)kind,(id_t)id,&info,options);
    int e=errno;
    printf("{\"event\":\"waitid\",\"phase\":");quoted(phase);
    printf(",\"api\":");quoted(api);
    printf(",\"kind\":%d,\"id\":%d,\"options\":%d,\"returncode\":%ld,\"errno\":%d,\"si_signo\":%d,\"si_errno\":%d,\"si_code\":%d,\"si_pid\":%d,\"si_uid\":%u,\"si_status\":%d,\"raw_siginfo\":\"",kind,id,options,rc,e,info.si_signo,info.si_errno,info.si_code,info.si_pid,info.si_uid,info.si_status);
    for (size_t i=0;i<sizeof(info);++i) printf("%02x",((unsigned char *)&info)[i]);
    printf("\",\"siginfo_bytes\":%zu,\"monotonic_ns\":%lld}\n",sizeof(info),now_ns());fflush(stdout);
    return rc==0 ? info.si_pid : -e;
}
static int pidfd(pid_t pid) {
    errno=0;int fd=(int)syscall(SYS_pidfd_open,pid,0);int e=errno;
    printf("{\"event\":\"pidfd_open\",\"pid\":%d,\"fd\":%d,\"errno\":%d}\n",pid,fd,e);fflush(stdout);
    return fd;
}
static void ready(int fd) {
    struct pollfd p={.fd=fd,.events=POLLIN};errno=0;
    int rc=poll(&p,1,2000);int e=errno;
    printf("{\"event\":\"pidfd_poll\",\"fd\":%d,\"returncode\":%d,\"errno\":%d,\"revents\":%d}\n",fd,rc,e,p.revents);fflush(stdout);
}
static int run_case(int adoption) {
    int gate[2],message[2];
    if (pipe2(gate,O_CLOEXEC) || pipe2(message,O_CLOEXEC)) return 10;
    pid_t leader=fork();
    if (leader==0) {
        close(gate[1]);close(message[0]);
        if (setpgid(0,0)) _exit(100);
        if (prctl(PR_SET_PDEATHSIG,SIGKILL)) _exit(101);
        pid_t descendant=0;
        if (adoption) {
            descendant=fork();
            if (descendant==0) {
                close(message[1]);
                char value;
                if (read(gate[0],&value,1)<0) _exit(102);
                _exit(43);
            }
            if (descendant<0) _exit(103);
        }
        if (write(message[1],&descendant,sizeof(descendant))!=sizeof(descendant)) _exit(104);
        close(message[1]);
        if (!adoption) {char value;if (read(gate[0],&value,1)<0) _exit(105);}
        _exit(42);
    }
    close(gate[0]);close(message[1]);
    if (leader<0) return 11;
    pid_t descendant=0;
    ssize_t got=read(message[0],&descendant,sizeof(descendant));close(message[0]);
    if (got!=sizeof(descendant)) {kill(leader,SIGKILL);waitpid(leader,NULL,0);close(gate[1]);return 12;}
    int leader_fd=pidfd(leader);
    int descendant_fd=descendant>0 ? pidfd(descendant) : -1;
    if (!adoption) {if (write(gate[1],"x",1)!=1) return 13;close(gate[1]);gate[1]=-1;}
    ready(leader_fd);snapshot("before-observation",leader,descendant);
    const int nowait=WEXITED|WNOHANG|WNOWAIT;
    for (int iteration=0;iteration<3;iteration++) {
        char phase[64];snprintf(phase,sizeof(phase),"before-kill-%d",iteration);
        observation(phase,"raw-syscall",P_PID,leader,nowait);snapshot(phase,leader,descendant);
        observation(phase,"raw-syscall",3,leader_fd,nowait);snapshot(phase,leader,descendant);
        observation(phase,"libc",P_PID,leader,nowait);snapshot(phase,leader,descendant);
    }
    errno=0;int rc=kill(-leader,SIGKILL);int e=errno;
    printf("{\"event\":\"kill-owned-group\",\"group\":%d,\"signal\":%d,\"returncode\":%d,\"errno\":%d}\n",leader,SIGKILL,rc,e);fflush(stdout);
    for (int iteration=0;iteration<3;iteration++) {
        char phase[64];snprintf(phase,sizeof(phase),"after-kill-%d",iteration);
        observation(phase,"raw-syscall",P_PID,leader,nowait);snapshot(phase,leader,descendant);
        observation(phase,"raw-syscall",3,leader_fd,nowait);snapshot(phase,leader,descendant);
        observation(phase,"libc",P_PID,leader,nowait);snapshot(phase,leader,descendant);
    }
    if (descendant>0) {
        if (gate[1]>=0) {close(gate[1]);gate[1]=-1;}
        ready(descendant_fd);
        observation("adopted-before-consume","raw-syscall",3,descendant_fd,nowait);snapshot("adopted-before-consume",leader,descendant);
        observation("adopted-consume","raw-syscall",3,descendant_fd,WEXITED|WNOHANG);snapshot("adopted-after-consume",leader,descendant);
        observation("adopted-repeat","raw-syscall",3,descendant_fd,WEXITED|WNOHANG);snapshot("adopted-repeat",leader,descendant);
        int status;errno=0;pid_t pid=waitpid(descendant,&status,WNOHANG);e=errno;
        printf("{\"event\":\"adopted-waitpid-cleanup\",\"returncode\":%d,\"errno\":%d}\n",pid,e);
        if (pid==0) {kill(descendant,SIGKILL);waitpid(descendant,&status,0);}
        close(descendant_fd);
    }
    observation("leader-before-consume","raw-syscall",P_PID,leader,nowait);snapshot("leader-before-consume",leader,descendant);
    observation("leader-consume","raw-syscall",P_PID,leader,WEXITED|WNOHANG);snapshot("leader-after-consume",leader,descendant);
    observation("leader-repeat","raw-syscall",3,leader_fd,WEXITED|WNOHANG);snapshot("leader-repeat",leader,descendant);
    int status;errno=0;pid_t pid=waitpid(leader,&status,WNOHANG);e=errno;
    printf("{\"event\":\"leader-waitpid-cleanup\",\"returncode\":%d,\"errno\":%d}\n",pid,e);
    if (pid==0) {kill(leader,SIGKILL);waitpid(leader,&status,0);}
    close(leader_fd);fflush(stdout);return 0;
}
static void *thread_case(void *unused) {(void)unused;return (void *)(long)run_case(0);}
int main(int argc,char **argv) {
    alarm(15);
    errno=0;int rc=prctl(PR_SET_CHILD_SUBREAPER,1);int e=errno;int value=-1;
    int getrc=prctl(PR_GET_CHILD_SUBREAPER,&value);
    printf("{\"event\":\"environment\",\"mode\":");quoted(argc>1?argv[1]:"direct");
    printf(",\"owner\":%d,\"parent\":%d,\"tid\":%ld,\"subreaper_set_rc\":%d,\"subreaper_errno\":%d,\"subreaper_get_rc\":%d,\"subreaper\":%d,\"siginfo_bytes\":%zu,\"sys_waitid\":%d,\"sys_pidfd_open\":%d,\"wexited\":%d,\"wnohang\":%d,\"wnowait\":%d}\n",getpid(),getppid(),syscall(SYS_gettid),rc,e,getrc,value,sizeof(siginfo_t),SYS_waitid,SYS_pidfd_open,WEXITED,WNOHANG,WNOWAIT);fflush(stdout);
    if (rc || getrc || value!=1) return 2;
    if (argc>1 && strcmp(argv[1],"threaded")==0) {
        pthread_t t;void *answer=NULL;
        if (pthread_create(&t,NULL,thread_case,NULL) || pthread_join(t,&answer)) return 3;
        return (int)(long)answer;
    }
    return run_case(argc>1 && strcmp(argv[1],"adoption")==0);
}
