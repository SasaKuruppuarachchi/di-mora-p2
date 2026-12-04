# Design-review notes (January 2018 revision)

These problems were found by reading the recovered schematic and netlist in 2026. They apply to **this** revision
only. The fabricated "TSR_ETCcontrol" board (April 2018) has a different layout and may already fix some of them,
but there are no files to check against. Several look like placeholder values that a designer fills in at
layout or ordering time. Use this list as a starting point when rebuilding the design; it does not describe how the
car's hardware actually behaved.

| # | Area | Observation | Suggestion |
|---|---|---|---|
| 1 | CAN | The MCP2551 connects to the Teensy's **UART1** (pin 0 RX1 to TXD, pin 1 TX1 to RXD). The Teensy 3.2's FlexCAN controller uses **pins 3 (CAN TX) and 4 (CAN RX)**, and those pins carry IN1/IN2 here. As drawn, the board cannot talk CAN through FlexCAN, and pin 0 (an input) drives TXD (also an input). | Move IN1/IN2 to other PWM pins (for example 9/10, 22/23) and connect pin 3 to TXD and pin 4 to RXD. |
| 2 | CAN | MCP2551 **VSS (pin 2) is not connected to GND**. It only reaches RS (pin 8) through R6. | Ground VSS. Connect RS to GND directly (high-speed mode) or through a slope resistor. |
| 3 | CAN | R5 across CANH/CANL is **1 kOhm**. | Use 120 Ohm if this node terminates the bus; otherwise leave it out. |
| 4 | Motor driver | The L298 sense resistors R3/R4 are **1 kOhm** each (500 Ohm in parallel). At that value the motor current is limited to a few tens of mA. | Typical values are 0.1-0.5 Ohm, 2 W or more. The value was probably a placeholder. |
| 5 | Power | L1 (10 uH) carries the whole board current, including the motor, but has a **0402** footprint. C8 is drawn as a polarised capacitor with a 2512 footprint. | Use a power inductor rated above the throttle-motor stall current. |
| 6 | BSPD | **uA741 on a single 5 V supply.** The 741's input common-mode range and output swing stay well away from both rails. Its output "low" (about 1-2 V) may never reach the 74LS logic-low threshold (0.8 V), and inputs near 0 V are outside its common-mode range. The December 2017 revision used LTC6255 rail-to-rail op-amps, which avoid this. | Use LM393/LM339 comparators (with pull-ups) or a rail-to-rail op-amp. 74HC logic (CMOS levels) also adds margin. |
| 7 | BSPD latch | The 74LS74's **D and CLK are tied together**. The flip-flop then samples D while D is itself switching, which is a race. There is also no power-on reset, so the latch can power up in either state, and the second flip-flop's inputs float. | Tie 1D high, clock on the fault signal, add a power-on reset on CLR (an RC network) and tie off the unused inputs. |
| 8 | BSPD timing | Only the brake path is delayed (R103/C102). The throttle path is not, so a short throttle blip during a long brake application trips at once. The delay comparator also reuses BSEREF, so retrimming the brake threshold changes the delay. | Delay the AND output, with its own reference, so the combined condition must persist for the time the rules specify. |
| 9 | Shutdown | D9/D10 form a **diode OR** onto P5. If "high" means "OK to run", either source alone keeps P5 high, so a BSPD trip could be masked by the Teensy (and vice versa). A 74LS output also cannot drive a relay directly. | Check the intended polarity. An AND arrangement (both must be OK) with a driver stage is the usual approach. The fabricated revision appears to add a relay header. |
| 10 | Safety default | EN_A is pulled **up** to 5 V (R1/R2). The bridge is therefore enabled while the MCU is in reset or unpowered. | Pull the enable down so a dead MCU de-energises the motor and the DV-E5 spring returns the plate to limp-home. |
| 11 | Teensy | The Teensy VIN is fed from the on-board 5 V. If USB is also plugged in during development, the two supplies back-feed each other. | Cut the Teensy's VIN/VUSB pad, or add a diode. |
| 12 | Labels | The BSPD sheet title reads "Break System Plausibility Device". The 1N5820 parts use a 1N4934 symbol whose description says "1 Amp Fast Recovery Rectifier". | "Brake"; fix the descriptions. |

## Rules context

Formula Student rules of the time required ETC cars to have redundant APPS, throttle-position plausibility checks,
and a stand-alone, non-programmable BSPD. The BSPD must open the shutdown circuit when hard braking and a significant
throttle opening occur together for longer than a short time. It must stay latched until reset by power-cycling.
The exact thresholds and clause numbers (2018 FS / FSUK rules) should be checked against the rulebook before quoting
them.
