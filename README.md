# SmartEye: WiFi vision + decision support

College hardware project for Dr. Fatma (Decision Support Systems × Artificial Vision & Pattern Recognition).

An **ESP32-CAM** (camera + WiFi) sends pictures over a phone hotspot to a laptop. **YOLO26** recognises people and belongings. A **rule-based decision support system** turns that into explained decisions (unattended bag, intruder, over capacity, empty room), shows a risk score, and sends **Telegram photo alerts** while the camera blinks its flash.

## Start here
| You are… | Open |
|---|---|
| Using SmartEye | `docs/SmartEye_Usage_Guide.pdf` (5 pages) |
| On the team | `docs/SmartEye_Technical_Report_for_the_Team.pdf` (13 pages) |
| Presenting | `docs/SmartEye_Presentation.pptx` (or the `.pdf`) |
| Testing | `docs/SmartEye_Remaining_Tests.pdf` (printable checklist) |

## Install and run (Windows or Linux)
| | Windows | Linux |
|---|---|---|
| 1. Install (once) | double-click `setup_windows.bat` | `./setup_linux.sh` |
| 2. Run | double-click `start_windows.bat` | `./start_linux.sh` |

The setup checks Python, creates `laptop/.venv`, installs PyTorch (GPU build on NVIDIA cards, CPU build otherwise), the libraries and the models, then runs the self-tests. Run it again any time to repair. Advanced: `python setup_env.py --check | --yes | --cpu`.

The start menu offers: SmartEye with the ESP32-CAM or the webcam, the **training wizard for a new room**, charts, Telegram setup, self-tests and repair.

Keys in the SmartEye window: `a` arm/disarm · `s` snapshot · `f` flash · `c` save a training picture · `t` Telegram test · `q` quit.

## Folder
| Path | What it is |
|---|---|
| `setup_*.bat/.sh`, `setup_env.py` | Environment check + installer (Windows/Linux) |
| `start_*.bat/.sh`, `launcher.py` | The menu |
| `laptop/smart_eye.py` | Main app: camera → YOLO → DSS → dashboard + alerts |
| `laptop/decision_engine.py` | The DSS: rules R1–R5, timers, weighted risk score, explanations |
| `laptop/train_new_environment.py` | Teach SmartEye a new room: collect → auto-label → review → train → use |
| `laptop/config.py` | All settings (camera address, thresholds, Telegram, room model) |
| `laptop/test_*.py` | Automatic tests (5 DSS + 5 training tools) |
| `laptop/esp32cam_simulator.py` | Use a phone (IP Webcam app) as a fake ESP32-CAM |
| `laptop/plot_session.py`, `telegram_get_chat_id.py` | Charts from the logs; Telegram helper |
| `firmware/SmartEye_CAM/` | ESP32-CAM firmware (Arduino) |
| `enclosure/` | Parametric 3D-printed case + print-shop quote files |
| `docs/` | Slides, guides, report, test checklist |
| `docs_source/`, `report_source/` | Sources of the PDFs/slides (`build_docs.py`, `make_slides.py`) |
| `SmartEye_Report.pdf` | The original research report & build guide (idea comparison, shopping, viva prep) |
| `testing/` | Showroom test plan and the phone-camera test sheet |
| `make_zip.py` | Builds `SmartEye.zip` for sharing (removes the Telegram token) |

## Status (1 Dec 2026)
- Automatic tests: 10/10 pass. Fresh Linux install verified (CPU) and GPU check on the T1200.
- First run on the real ESP32-CAM: ≈ 11 FPS via `smarteye.local`; unattended and intruder alerts fired. A dark backpack in dim light was missed.
- Training pipeline verified on sample pictures; not yet on the demo room.
- **Not yet tested:** Windows, the showroom, the full rule set with the real camera. See `docs/SmartEye_Remaining_Tests.pdf`.
