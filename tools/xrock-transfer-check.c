#define _GNU_SOURCE
/* Preload only into xrock's RAM upload command. Reports Rockchip CODE471/472
 * USB control-transfer progress and fails on a short transfer. Preserve
 * xrock's per-request timeout exactly; a forced timeout broke Red1NC's final
 * upload requests in earlier diagnostics. Use an outer command bound. */
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef int (*control_transfer_fn)(void *, uint8_t, uint8_t, uint16_t, uint16_t,
                                   unsigned char *, uint16_t, unsigned int);
static unsigned long long completed;
static uint16_t last_code;

__attribute__((destructor)) static void report_final_transfer(void)
{
    if (last_code)
        fprintf(stderr, "transfer probe: final code=0x%x sent=%llu\n", last_code, completed);
}

int libusb_control_transfer(void *handle, uint8_t request_type, uint8_t request,
                            uint16_t value, uint16_t index, unsigned char *data,
                            uint16_t length, unsigned int timeout)
{
    static control_transfer_fn original;
    if (!original) {
        original = (control_transfer_fn)dlsym(RTLD_NEXT, "libusb_control_transfer");
        if (!original) {
            fprintf(stderr, "transfer probe: missing libusb symbol\n");
            exit(3);
        }
    }
    if (request == 0x0c && index != last_code) {
        if (last_code)
            fprintf(stderr, "transfer probe: phase complete code=0x%x sent=%llu\n", last_code, completed);
        fprintf(stderr, "transfer probe: begin code=0x%x\n", index);
        completed = 0;
        last_code = index;
    }
    if (request == 0x0c && index == 0x471)
        fprintf(stderr, "transfer probe: SRAM request offset=%llu bytes=%u\n", completed, length);
    if (request == 0x0c && length < 4096)
        fprintf(stderr, "transfer probe: final request code=0x%x offset=%llu bytes=%u timeout=%u\n",
                index, completed, length, timeout);
    int result = original(handle, request_type, request, value, index, data,
                          length, timeout);
    if (request == 0x0c) {
        if (result != length) {
            fprintf(stderr, "transfer probe: failed code=0x%x sent=%llu requested=%u result=%d\n",
                    index, completed, length, result);
            fflush(stderr);
            exit(2);
        }
        completed += result;
        if (completed % (512 * 1024) < length) {
            fprintf(stderr, "transfer probe: code=0x%x sent=%llu\n", index, completed);
            fflush(stderr);
        }
    }
    return result;
}
