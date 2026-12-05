// DI-MORA P2 ETC firmware -- 2026 RECONSTRUCTION (the 2018 firmware is lost).
//
// Tunable constants. Units: volts at the sensor pin (0..5 V, before the board's 2/3 ADC
// divider), percent (0..100) for pedal/throttle, milliseconds, amps.
// Values marked "verify" must be checked on the car / against the current rulebook.
#pragma once
#include <stdint.h>

namespace etc {

// ------------------------------------------------------------------ timing
static const uint32_t CONTROL_PERIOD_US = 1000;      // 1 kHz control loop
static const float DT_S = 0.001f;
static const uint32_t STARTUP_MS = 200;              // settle filters before closing the loop

// ------------------------------------------------------------------ sensor ranges (rule intent:
// an open or shorted sensor wire must be detected and treated as an implausibility)
static const float SENSOR_MIN_V = 0.25f;             // below = short to GND / open with pull-down
static const float SENSOR_MAX_V = 4.75f;             // above = short to 5 V / open with pull-up
static const float SUPPLY_MIN_V = 4.5f;              // sensor supply A/B window
static const float SUPPLY_MAX_V = 5.5f;
static const float BATTERY_LOW_V = 9.0f;             // warning only

// ------------------------------------------------------------------ plausibility (FS 2018 rule
// intent, paraphrased -- check the rulebook text before scrutineering):
//  * two APPS; >10 percentage points disagreement for >100 ms = implausibility -> cut ETC power
//  * same for the two throttle position sensors
//  * sensor out of range = implausibility
//  * actual throttle position differing from target by >10 pp for >500 ms -> open the shutdown circuit
//  * brake engaged while APPS > 25 % -> throttle closed until APPS < 5 % (EV-style check, kept as
//    an option because the 2018 CV ETC rules referenced it; disable with BRAKE_APPS_CHECK = false)
static const float APPS_DEV_PCT = 10.0f;
static const uint32_t APPS_DEV_MS = 100;
static const float TPS_DEV_PCT = 10.0f;
static const uint32_t TPS_DEV_MS = 100;
static const uint32_t RANGE_FAULT_MS = 100;
static const float TARGET_DEV_PCT = 10.0f;
static const uint32_t TARGET_DEV_MS = 500;
static const bool BRAKE_APPS_CHECK = true;
static const float BRAKE_APPS_TRIP_PCT = 25.0f;
static const float BRAKE_APPS_RESET_PCT = 5.0f;
static const float BSE_BRAKE_ON_V = 1.0f;            // "brakes engaged" sensor voltage (verify on car)
static const uint32_t RECOVER_MS = 1000;             // fault clear + pedal released this long -> RUN again
static const float PEDAL_RELEASED_PCT = 5.0f;

// ------------------------------------------------------------------ motor / control
static const float DUTY_MAX = 0.90f;                 // |duty| limit in RUN
static const float CURRENT_LIMIT_A = 7.0f;           // sustained current -> fold back
static const uint32_t CURRENT_LIMIT_MS = 300;
static const float CURRENT_TRIP_A = 20.0f;           // instantaneous -> fault (short / stall)
static const float PWM_FREQ_HZ = 20000.0f;

// PID on throttle position in percent; output is H-bridge duty (-1..1, + opens)
static const float PID_KP = 0.050f;                  // duty per %
static const float PID_KI = 3.00f;                   // duty per %.s
static const float PID_KD = 0.0006f;                 // duty per %/s (on measurement)
static const float PID_D_FC_HZ = 80.0f;              // derivative low-pass
static const float PID_I_LIMIT = 0.40f;              // integrator clamp (duty)
static const float PID_I_ZONE_PCT = 5.0f;            // integrate only near the target (integral separation)

// Return-spring feed-forward. The DV-E5 spring pulls the plate towards the limp-home position
// from both sides: duty_ff = SPRING_PRELOAD * sign(target - limp) + SPRING_GAIN * (target - limp)
static const float SPRING_PRELOAD = 0.10f;           // duty to break away from limp (verify, cal sweep)
static const float SPRING_GAIN = 0.0025f;            // duty per % away from limp
static const float SPRING_DEADBAND_PCT = 0.5f;

// ------------------------------------------------------------------ gear-shift requests (CAN1 0x0A2
// GEAR_TORQUE_REQ, layout owned by the gear controller: daq/spec/dbc_change_requests/gear.md)
static const uint16_t BLIP_MAX_MS = 150;             // total per shift; well below the BSPD timer (0.3 s)
static const uint16_t CUT_MAX_MS = 150;
static const float BLIP_MAX_PCT = 20.0f;             // = BSPD throttle threshold (25 %) - 5 %, as the GCU caps it
static const uint32_t SHIFT_MIN_GAP_MS = 300;        // between blips: lets the BSPD timer capacitor discharge
static const uint32_t SHIFT_FRAME_TIMEOUT_MS = 30;   // intervention dropped if the GCU stops streaming

// ------------------------------------------------------------------ calibration
static const uint16_t CAL_KEY = 0xCA1B;              // ETC_CMD.CalKey must match
static const float CAL_MIN_APPS_SPAN_V = 1.0f;
static const float CAL_MIN_TPS_SPAN_V = 2.0f;
static const float CAL_CLOSE_DUTY = -0.35f;
static const float CAL_OPEN_DUTY = 0.50f;
static const uint32_t CAL_PHASE_MS = 400;
static const uint32_t SPRING_RETURN_MAX_MS = 500;    // rule intent: throttle back to idle quickly when unpowered

// ------------------------------------------------------------------ hardware scaling (board rev 2026)
static const float ADC_VREF = 3.3f;
static const float ADC_FULL = 4095.0f;
static const float SENSOR_DIV = 1.5f;                // 10k/20k divider: sensor V = ADC V * 1.5
static const float VBAT_DIV = 122.0f / 22.0f;
static const float IS_GAIN_A_PER_V = 8.5f;           // BTS7960 kILIS ~8500, 1k on the IBT-2 -> 8.5 A/V

}  // namespace etc
