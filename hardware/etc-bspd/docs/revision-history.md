# Revision history (reconstructed)

Sources: the Altium ECO logs (`Project Logs for TSR_ETC/`), the Altium local-history snapshots (`History/*.Zip`,
parsed for component lists), the file timestamps of the backup and of a second copy recovered from the Recycle Bin,
and the 2018 progress-review slides and report. Times are local (Sri Lanka). The Recycle Bin copy (`trash_TSR_ETC.rar`)
is **byte-identical** to the backup copy, file for file, so there is only one final revision.

| Date | What changed | Evidence |
|---|---|---|
| 2017-09-15 | Project `TSR_ETC` created with an empty `Sheet1`. First BSPD schematic annotated: C1-C2, D1, Q1-Q2, R1-R7, U1-U4. This is the same part set as the December revision (three op-amps, two NPNs, one flip-flop), so the BSPD architecture dates from September 2017. | `TSR_ETC.~(1).PrjPcb`, `ETC_BSPD.~(1)`, ECO 9-15-2017 |
| 2017-12-14 | `ETC_Main` sheet started: IC1 (L298N), P1/P2/P4, C7/C8, D2-D5, R8/R9. | `ETC_Main.~(1)`, ECO 12-14-2017 |
| 2017-12-21 | More motor-clamp diodes (D6-D9). BSPD rev 10: **LTC6255 rail-to-rail op-amps** (3x), 2x NPN, an **SN74LVC1G175** single D flip-flop as the latch, and a single TPS input. | ECO 12-21-2017, `ETC_BSPD.~(10)` |
| 2017-12-26 | ETC_Main: R10/R11 added (33 parts in total: Teensy 3.2, MCP2551, LT1084-5, L298N, 9 diodes). | ECO 12-26-2017, `ETC_Main.~(9)` |
| 2018-01-03 | BSPD rev 11: **dual-TPS** checking (TPS1/TPS2 with separate references TPSREF1/TPSREF2), a 4th LTC6255, 2 more NPNs. | ECO 1-3-2018 (x2), `ETC_BSPD.~(11)` |
| 2018-01-09 (afternoon) | BSPD redesigned in **through-hole DIP parts**: 4x uA741CN, SN74LS08 (AND), SN74LS32 (OR), SN74LS74 (latch), plus 0.1 uF decoupling on every IC. | ECOs 1:24-3:06 PM, `ETC_BSPD.~(12)`-`~(17)` |
| 2018-01-09 18:00-18:28 | PCB `ETCMainWithBSPD.PcbDoc` created and parts imported (3 ECO passes). Re-annotation puts the BSPD parts in the 100 range (C100-C108, R100-R106, U100-U106, D100). | PCB ECOs 6:00, 6:12, 6:15, 6:28 PM, sch ECOs 6:25-6:27 PM |
| 2018-01-10 11:22 | **Shutdown header** P5 and diodes D9/D10 added (OR of `ADVSHUTDOWN` and Teensy `SHUTDOWN`). | ECO 1-10-2018 11:21/11:22 AM, `ETC_Main.~(16)` |
| 2018-01-10 12:10 | Net `5VA` renamed `5V`. | PCB ECO 12:10 PM, `ETC_Main.~(17)` |
| 2018-01-10 13:09 | Sensor supplies (APPS, BSE, throttle-body TPS) moved from 5 V to **3.3VA** (the Teensy's 3.3 V) to match the ADC range. Rooms `ETC_Main` / `ETC_BSPD` defined. | PCB ECO 1:09 PM |
| 2018-01-11 08:42 | Last save of the PCB: placement complete, **unrouted**. This is the revision in this repository. | file timestamps |
| Jan 2018 | BSPD breadboard test with an oscilloscope; routed PCB screenshot labelled "Tested and ready to manufacture". | Progress-review slides |
| 2018-04-12 | Fabricated **"TSR_ETCcontrol"** PCB photographed: a different layout with an off-board motor driver (`IBT2in`/`IBT2out`) and `DVE5out`, `BSPDin/out` and relay headers. **No design files recovered.** | team photo (EXIF date) |
| July 2018 | Car (DI-MORA P2) competes at FSUK 2018, Silverstone. | team photos |

The `History/4843AB50/` folder is empty. `Sheet1.SchDocPreview` (15 Sep 2017) is a preview of an empty sheet.
