// Copyright (c) 2026 The kirima-db Authors
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
// A trial producer for kirima-db make --events. Loaded only by the simulator.
#include "sv_vpi_user.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <initializer_list>
#include <string>

namespace {
std::FILE* output = nullptr;
unsigned long long count = 0;
unsigned long long omitted = 0;

unsigned long long ticks(const s_vpi_time& time) {
    return (static_cast<unsigned long long>(time.high) << 32) | time.low;
}

unsigned long long now() {
    s_vpi_time time{vpiSimTime, 0, 0, 0};
    vpi_get_time(nullptr, &time);
    return ticks(time);
}

void stop(const char* reason) {
    std::fprintf(stderr, "kirima-db recorder: %s\n", reason);
    if (output) std::fclose(output);
    output = nullptr;  // no end line, so no finished recording
}

std::string name(vpiHandle object) {
    const char* full = vpi_get_str(vpiFullName, object);
    if (!full || !*full || std::strlen(full) > 1024) return {};
    bool first = true;
    for (auto p = full; *p; ++p) {
        if (*p == '.' && !first) {
            first = true;
            continue;
        }
        if (!((*p >= 'a' && *p <= 'z') || (*p >= 'A' && *p <= 'Z') || *p == '_' ||
              (!first && ((*p >= '0' && *p <= '9') || *p == '$')))) return {};
        first = false;
    }
    return first ? "" : full;
}

PLI_INT32 attempt(PLI_INT32 reason, p_vpi_time time, vpiHandle object, p_vpi_attempt_info info, PLI_BYTE8*) {
    if (!output) return 0;
    const auto path = name(object);
    if (path.empty()) {
        ++omitted;
        return 0;
    }
    // The kill callback gives no start time. A pending attempt would be misleading.
    if (reason == cbAssertionKill || !time || !info) {
        stop("cannot identify the attempt");
        return 0;
    }
    const char* result = reason == cbAssertionStart ? "start" :
                         reason == cbAssertionSuccess ? "pass" :
                         reason == cbAssertionVacuousSuccess ? "vacuous" :
                         reason == cbAssertionFailure ? "fail" : "disabled";
    if (std::fprintf(output, "%s %s %llu %llu\n", result, path.c_str(), ticks(info->attemptStartTime), ticks(*time)) < 0)
        stop("write failed");
    ++count;
    return 0;
}

PLI_INT32 statement(p_cb_data data) {
    if (!output) return 0;
    auto left = data->obj ? vpi_handle(vpiLhs, data->obj) : nullptr;
    auto kind = left ? vpi_get(vpiType, left) : 0;
    auto path = left ? name(left) : "";
    if (path.empty() || (kind != vpiReg && kind != vpiNet && kind != vpiBitVar)) {
        ++omitted;
        return 0;
    }
    s_vpi_value value{};
    value.format = vpiBinStrVal;
    vpi_get_value(left, &value);
    auto bits = value.value.str;
    if (!bits || !*bits || std::strlen(bits) > 65536 || bits[std::strspn(bits, "01xz")]) {
        stop("unsupported force value");
        return 0;
    }
    if (std::fprintf(output, "%s %s %llu %s\n", data->reason == cbForce ? "force" : "release",
                     path.c_str(), now(), bits) < 0) stop("write failed");
    ++count;
    return 0;
}

PLI_INT32 finish(p_cb_data) {
    if (output) {
        const auto wrote = std::fprintf(output, "end %llu %llu %llu\n", now(), count, omitted);
        const auto closed = std::fclose(output);
        output = nullptr;
        if (wrote < 0 || closed != 0) stop("could not finish the recording");
    }
    return 0;
}

bool listen(int reason, PLI_INT32 (*function)(p_cb_data)) {
    s_cb_data cb{};
    cb.reason = reason;
    cb.cb_rtn = function;
    return vpi_register_cb(&cb) != nullptr;
}

const char* run_id() {
    s_vpi_vlog_info args{};
    if (!vpi_get_vlog_info(&args)) return nullptr;
    const char* id = nullptr;
    constexpr char prefix[] = "+KSDB_RUN=";
    for (int i = 0; i < args.argc; ++i) {
        auto arg = args.argv[i];
        if (std::strncmp(arg, prefix, sizeof(prefix) - 1) != 0) continue;
        if (id) return nullptr;
        id = arg + sizeof(prefix) - 1;
        if (std::strlen(id) != 32 || std::strspn(id, "0123456789abcdef") != 32) return nullptr;
    }
    return id;
}

PLI_INT32 begin(p_cb_data) {
    auto file = std::getenv("KIRIMA_DB_EVENTS");
    auto id = run_id();
    if (!file || !id || !(output = std::fopen(file, "wx"))) {
        stop("need a new KIRIMA_DB_EVENTS file and one +KSDB_RUN=<32 lower-case hex digits>");
        return 0;
    }
    if (std::fprintf(output, "ksdb-vpi-1 %s %d\n", id, vpi_get(vpiTimePrecision, nullptr)) < 0 ||
        !listen(cbEndOfSimulation, finish) || !listen(cbForce, statement) || !listen(cbRelease, statement)) {
        stop("could not start the recorder");
        return 0;
    }
    if (auto all = vpi_iterate(vpiAssertion, nullptr)) {
        while (auto object = vpi_scan(all)) {
            if (vpi_get(vpiType, object) != vpiAssert) continue;
            for (int reason : {cbAssertionStart, cbAssertionSuccess, cbAssertionFailure, cbAssertionVacuousSuccess,
                               cbAssertionDisabledEvaluation, cbAssertionKill}) {
                if (!vpi_register_assertion_cb(object, reason, attempt, nullptr)) {
                    stop("could not register an assertion callback");
                    return 0;
                }
            }
        }
    }
    return 0;
}

void install() {
    if (!listen(cbStartOfSimulation, begin)) stop("could not register the recorder");
}
}  // namespace

extern "C" {
void (*vlog_startup_routines[])() = {install, nullptr};
}
