#define _GNU_SOURCE 1
#define HAVE_OPENAT 1
#define D_INO_IN_DIRENT 1
#define HAVE_MINIMALLY_WORKING_GETCWD 0
#define HAVE_MSVC_INVALID_PARAMETER_HANDLER 0
#define GETCWD_RETURN_TYPE char *
#define __stat64_t64 stat
#define __lstat64_time64 lstat
#define __fstat64_time64 fstat
#define __fstatat64_time64 fstatat
#define rpl_getcwd trnm_reference_generic_getcwd
