/* Qualification-only observation of real, unchanged SQLite calls.
 * The two fixtures use SQLite's documented progress cancellation and authorizer denial.
 * No SQLite/provider return value, statement result, handle or errno is replaced.
 * This object is linked around captured production objects or an unchanged
 * original Rust adapter. It is never part of the production provider build.
 */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <limits.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "sqlite3.h"

enum { Q_PREPARE2=1, Q_PREPARE3=2, Q_STEP=3, Q_FINALIZE=4,
       Q_CLOSE=5, Q_CLOSE2=6, Q_OPEN2=7, Q_ARM=8, Q_DISARM=9,
       Q_PROGRESS=10, Q_START=11, Q_FINISH=12, Q_AUTHORIZATION=13 };
enum { Q_PASSIVE=0, Q_COMMIT_INTERRUPT=1, Q_COMMIT_AUTH_DENY=2 };
enum { Q_SQL_MAX=8192, Q_DATABASE_MAX=64 };
typedef struct {
    unsigned char magic[8];
    uint64_t sequence,event,phase,mode,statement,database,code,system_errno;
    uint64_t sql_bytes,live_statements,autocommit,progress_calls,faults,auxiliary;
} q_record;
_Static_assert(sizeof(q_record)==120,"Exact observer event ABI");

static int q_fd=-1,q_mode=-1,q_error,q_finished,q_progress_once;
static uint64_t q_sequence,q_progress_calls,q_faults;
static sqlite3 *q_databases[Q_DATABASE_MAX];
/* 1 means live. 2 means closed-v2 with outstanding objects; do not inspect it. */
static unsigned char q_database_states[Q_DATABASE_MAX];

static int q_index(sqlite3 *db) {
    for(int i=0;i<Q_DATABASE_MAX;i++) if(q_databases[i]==db) return i;
    return -1;
}
static void q_live(sqlite3 *db) {
    if(!db) return;
    int at=q_index(db);
    if(at<0) for(int i=0;i<Q_DATABASE_MAX;i++) if(q_database_states[i]==0) { at=i; break; }
    if(at<0) { q_error=1; return; }
    q_databases[at]=db; q_database_states[at]=1;
}
static uint64_t q_statement_count(sqlite3 *db) {
    int at=q_index(db);
    if(!db || at<0 || q_database_states[at]!=1) return UINT64_MAX;
    uint64_t n=0;
    for(sqlite3_stmt *stmt=sqlite3_next_stmt(db,0);stmt;stmt=sqlite3_next_stmt(db,stmt)) {
        if(++n>1000000) { q_error=1; return UINT64_MAX; }
    }
    return n;
}
static uint64_t q_autocommit(sqlite3 *db) {
    int at=q_index(db);
    if(!db || at<0 || q_database_states[at]!=1) return UINT64_MAX;
    return (uint64_t)sqlite3_get_autocommit(db);
}
static void q_write(const void *data,size_t n) {
    const unsigned char *at=data;
    while(n) {
        ssize_t made=write(q_fd,at,n);
        if(made<0 && errno==EINTR) continue;
        if(made<=0) { q_error=1; return; }
        at+=(size_t)made; n-=(size_t)made;
    }
}
static void q_emit(unsigned event,unsigned phase,sqlite3_stmt *stmt,sqlite3 *db,
                   uint64_t code,int system_errno,const char *sql,size_t bytes,
                   uint64_t auxiliary,int inspect) {
    if(q_mode<0 || q_finished) return;
    int preserved=errno;
    q_record value={{'S','Q','L','Q','0','0','0','2'},++q_sequence,event,phase,
        (uint64_t)q_mode,(uint64_t)(uintptr_t)stmt,(uint64_t)(uintptr_t)db,code,
        (uint64_t)(unsigned)system_errno,bytes,
        inspect?q_statement_count(db):UINT64_MAX,
        inspect?q_autocommit(db):UINT64_MAX,q_progress_calls,q_faults,auxiliary};
    q_write(&value,sizeof(value));
    if(bytes) q_write(sql,bytes);
    errno=preserved;
}
static size_t q_copy_sql(char *out,const char *sql,int bytes) {
    if(!sql) return 0;
    size_t n=bytes<0?strnlen(sql,Q_SQL_MAX):(size_t)bytes;
    if(n>=Q_SQL_MAX) { q_error=1; n=Q_SQL_MAX-1; }
    if(n) memcpy(out,sql,n);
    out[n]=0; return n;
}
static int q_commit(const char *sql,size_t n) {
    while(n && (sql[n-1]==' ' || sql[n-1]=='\t' || sql[n-1]=='\r' ||
                 sql[n-1]=='\n' || sql[n-1]==';' || sql[n-1]==0)) n--;
    while(n && (*sql==' ' || *sql=='\t' || *sql=='\r' || *sql=='\n')) { sql++; n--; }
    return n==6 && memcmp(sql,"COMMIT",6)==0;
}
static int q_cancel(void *unused) {
    (void)unused;
    int saved=errno;
    q_progress_calls++;
    int answer=q_progress_once==0;
    q_progress_once=1;
    /* A progress callback must not modify or call back into its connection. */
    q_emit(Q_PROGRESS,1,0,0,(uint64_t)answer,saved,0,0,0,0);
    errno=saved;
    return answer;
}
__attribute__((visibility("default")))
int trnm_snapshot_sql_observer_finish(void) {
    if(q_mode<0) return 1;
    if(!q_finished) {
        uint64_t live=0,zombies=0;
        for(int i=0;i<Q_DATABASE_MAX;i++) {
            live+=q_database_states[i]==1;
            zombies+=q_database_states[i]==2;
        }
        q_emit(Q_FINISH,1,0,0,(uint64_t)q_error,errno,0,0,(live<<32)|zombies,0);
        q_finished=1;
    }
    return q_error;
}
static void q_exit(void) { (void)trnm_snapshot_sql_observer_finish(); }
__attribute__((constructor))
static void q_initialize(void) {
    const char *mode=getenv("TRNM_HIA_SNAPSHOT_LATE_SQL_CASE");
    const char *descriptor=getenv("TRNM_HIA_SNAPSHOT_LATE_SQL_FD");
    if(!mode && !descriptor) return;
    if(!mode || !descriptor) _Exit(121);
    if(strcmp(mode,"passive")==0) q_mode=Q_PASSIVE;
    else if(strcmp(mode,"commit-interrupt")==0) q_mode=Q_COMMIT_INTERRUPT;
    else if(strcmp(mode,"commit-authorization-denied")==0) q_mode=Q_COMMIT_AUTH_DENY;
    else _Exit(122);
    errno=0; char *end=0; long fd=strtol(descriptor,&end,10);
    if(errno || !*descriptor || *end || fd<3 || fd>INT_MAX) _Exit(123);
    q_fd=(int)fd;
    if(atexit(q_exit)!=0) _Exit(124);
    const char *source=sqlite3_sourceid();
    q_emit(Q_START,1,0,0,(uint64_t)sqlite3_libversion_number(),errno,
           source,strlen(source),sizeof(void *),0);
}

extern int __real_sqlite3_open_v2(const char *,sqlite3 **,int,const char *);
int __wrap_sqlite3_open_v2(const char *name,sqlite3 **out,int flags,const char *vfs) {
    if(q_mode<0) return __real_sqlite3_open_v2(name,out,flags,vfs);
    int before=errno; char sql[Q_SQL_MAX]; size_t n=q_copy_sql(sql,name,-1);
    q_emit(Q_OPEN2,0,0,0,0,before,sql,n,(uint64_t)(unsigned)flags,0); errno=before;
    int code=__real_sqlite3_open_v2(name,out,flags,vfs); int saved=errno;
    sqlite3 *db=out?*out:0;
    if(db && code==SQLITE_OK) q_live(db);
    q_emit(Q_OPEN2,1,0,db,(uint64_t)(unsigned)code,saved,sql,n,
           (uint64_t)(unsigned)flags,code==SQLITE_OK); errno=saved; return code;
}

static int q_authorize(void *unused,int action,const char *name,const char *detail,
                       const char *database_name,const char *trigger) {
    (void)unused; (void)detail; (void)database_name; (void)trigger;
    int saved=errno;
    int answer=action==SQLITE_TRANSACTION && name && strcmp(name,"COMMIT")==0
        ? SQLITE_DENY : SQLITE_OK;
    char copy[Q_SQL_MAX]; size_t n=q_copy_sql(copy,name,-1);
    /* This callback only records the actual authorization request and answers it.
     * It never calls an API that modifies the invoking SQLite connection. */
    q_emit(Q_AUTHORIZATION,1,0,0,(uint64_t)answer,saved,copy,n,(uint64_t)(unsigned)action,0);
    errno=saved; return answer;
}
static int q_prepare_before(sqlite3 *db,const char *sql,size_t n) {
    if(q_mode!=Q_COMMIT_AUTH_DENY || q_faults || !q_commit(sql,n)) return 0;
    int code=sqlite3_set_authorizer(db,q_authorize,0);
    if(code!=SQLITE_OK) { q_error=1; return 0; }
    q_faults++;
    q_emit(Q_ARM,0,0,db,(uint64_t)(unsigned)code,errno,sql,n,SQLITE_TRANSACTION,1);
    return 1;
}
static void q_prepare_after(sqlite3 *db,const char *sql,size_t n,int armed) {
    if(!armed) return;
    int code=sqlite3_set_authorizer(db,0,0);
    if(code!=SQLITE_OK) q_error=1;
    q_emit(Q_DISARM,1,0,db,(uint64_t)(unsigned)code,errno,sql,n,0,1);
}
extern int __real_sqlite3_prepare_v2(sqlite3 *,const char *,int,sqlite3_stmt **,const char **);
int __wrap_sqlite3_prepare_v2(sqlite3 *db,const char *sql,int bytes,sqlite3_stmt **out,const char **tail) {
    if(q_mode<0) return __real_sqlite3_prepare_v2(db,sql,bytes,out,tail);
    int before=errno; char copy[Q_SQL_MAX]; size_t n=q_copy_sql(copy,sql,bytes);
    q_emit(Q_PREPARE2,0,0,db,0,before,copy,n,0,1);
    int armed=q_prepare_before(db,copy,n); errno=before;
    int code=__real_sqlite3_prepare_v2(db,sql,bytes,out,tail); int saved=errno;
    q_prepare_after(db,copy,n,armed);
    q_emit(Q_PREPARE2,1,out?*out:0,db,(uint64_t)(unsigned)code,saved,copy,n,0,1);
    errno=saved; return code;
}
extern int __real_sqlite3_prepare_v3(sqlite3 *,const char *,int,unsigned,sqlite3_stmt **,const char **);
int __wrap_sqlite3_prepare_v3(sqlite3 *db,const char *sql,int bytes,unsigned flags,sqlite3_stmt **out,const char **tail) {
    if(q_mode<0) return __real_sqlite3_prepare_v3(db,sql,bytes,flags,out,tail);
    int before=errno; char copy[Q_SQL_MAX]; size_t n=q_copy_sql(copy,sql,bytes);
    q_emit(Q_PREPARE3,0,0,db,0,before,copy,n,flags,1);
    int armed=q_prepare_before(db,copy,n); errno=before;
    int code=__real_sqlite3_prepare_v3(db,sql,bytes,flags,out,tail); int saved=errno;
    q_prepare_after(db,copy,n,armed);
    q_emit(Q_PREPARE3,1,out?*out:0,db,(uint64_t)(unsigned)code,saved,copy,n,flags,1);
    errno=saved; return code;
}
extern int __real_sqlite3_step(sqlite3_stmt *);
int __wrap_sqlite3_step(sqlite3_stmt *stmt) {
    if(q_mode<0) return __real_sqlite3_step(stmt);
    int before=errno; char sql[Q_SQL_MAX]; size_t n=q_copy_sql(sql,sqlite3_sql(stmt),-1);
    sqlite3 *db=sqlite3_db_handle(stmt);
    q_emit(Q_STEP,0,stmt,db,0,before,sql,n,0,1);
    int interrupt=q_mode==Q_COMMIT_INTERRUPT && !q_faults && q_commit(sql,n);
    if(interrupt) {
        q_faults++; q_progress_once=0;
        sqlite3_progress_handler(db,1,q_cancel,0);
        q_emit(Q_ARM,0,stmt,db,0,errno,sql,n,1,1);
    }
    errno=before;
    int code=__real_sqlite3_step(stmt); int saved=errno;
    if(interrupt) {
        sqlite3_progress_handler(db,0,0,0);
        q_emit(Q_DISARM,1,stmt,db,0,errno,sql,n,q_progress_calls,1);
    }
    q_emit(Q_STEP,1,stmt,db,(uint64_t)(unsigned)code,saved,sql,n,0,1);
    errno=saved; return code;
}
extern int __real_sqlite3_finalize(sqlite3_stmt *);
int __wrap_sqlite3_finalize(sqlite3_stmt *stmt) {
    if(q_mode<0) return __real_sqlite3_finalize(stmt);
    int before=errno; char sql[Q_SQL_MAX]; size_t n=stmt?q_copy_sql(sql,sqlite3_sql(stmt),-1):0;
    sqlite3 *db=stmt?sqlite3_db_handle(stmt):0;
    q_emit(Q_FINALIZE,0,stmt,db,0,before,sql,n,0,1); errno=before;
    int code=__real_sqlite3_finalize(stmt); int saved=errno;
    /* Only the recorded address is used after destruction, never stmt memory. */
    q_emit(Q_FINALIZE,1,stmt,db,(uint64_t)(unsigned)code,saved,sql,n,0,1);
    errno=saved; return code;
}
extern int __real_sqlite3_close(sqlite3 *);
int __wrap_sqlite3_close(sqlite3 *db) {
    if(q_mode<0) return __real_sqlite3_close(db);
    int before=errno;
    q_emit(Q_CLOSE,0,0,db,0,before,0,0,0,1); errno=before;
    int code=__real_sqlite3_close(db); int saved=errno;
    if(db && code==SQLITE_OK) { int at=q_index(db); if(at>=0) q_database_states[at]=0; }
    q_emit(Q_CLOSE,1,0,db,(uint64_t)(unsigned)code,saved,0,0,0,code!=SQLITE_OK);
    errno=saved; return code;
}
extern int __real_sqlite3_close_v2(sqlite3 *);
int __wrap_sqlite3_close_v2(sqlite3 *db) {
    if(q_mode<0) return __real_sqlite3_close_v2(db);
    int before=errno; uint64_t statements=q_statement_count(db);
    q_emit(Q_CLOSE2,0,0,db,0,before,0,0,0,1); errno=before;
    int code=__real_sqlite3_close_v2(db); int saved=errno;
    if(db && code==SQLITE_OK) {
        int at=q_index(db);
        if(at>=0) q_database_states[at]=statements==0?0:2;
    }
    q_emit(Q_CLOSE2,1,0,db,(uint64_t)(unsigned)code,saved,0,0,statements,code!=SQLITE_OK);
    errno=saved; return code;
}
