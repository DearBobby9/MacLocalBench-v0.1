#include <libproc.h>
#include <stdint.h>
#include <sys/proc_info.h>
#include <sys/resource.h>

int group_pids(int group, int *pids, int capacity) {
    int bytes = proc_listpids(PROC_PGRP_ONLY, group, pids, capacity * sizeof(*pids));
    return bytes / sizeof(*pids);
}

int process_memory(int pid, uint64_t *footprint, uint64_t *resident, uint64_t *peak) {
    struct rusage_info_v4 usage = {0};
    if (proc_pid_rusage(pid, RUSAGE_INFO_V4, (rusage_info_t *)&usage) != 0) {
        return -1;
    }
    *footprint = usage.ri_phys_footprint;
    *resident = usage.ri_resident_size;
    *peak = usage.ri_lifetime_max_phys_footprint;
    return 0;
}
