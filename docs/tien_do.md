# Tiến độ dự án

Cập nhật: 2026-12-20

| Phần | Tiến độ |
|------|---------|
| V1: web điều khiển, lộ trình, hiệu chỉnh, bộ bù, OTA, park | 85% |
| Điều khiển từ chương trình (`go`, `grip`, phản hồi, `vision/arm.py`) | 85%: code và test xong, chờ nạp và thử tay thật |
| Vision | khoảng 22%: bước 1 và 2 xong trên ảnh giả lập, chờ thử bằng camera và vật thật |

## Đang làm (2026-12-16): tạm dừng vision, chuyển sang chạy tay máy thật bằng web
- Nam bảo bỏ qua vision, giờ làm sao điều khiển tay thật bằng web.
- Firmware build được (2026-12-16): flash 75% (khoảng 960 KB / 1.280 KB).
- Nạp lần đầu bằng cáp thành công (2026-12-16):
  - ESP32 của Nam: ESP32-D0WD-V3, chip USB CH340, cổng `/dev/cu.usbserial-110`, MAC 38:3e:51:58:b4:00;
  - qua hub USB-C của Nam thì Mac không thấy ESP32; cắm thẳng vào Mac thì được;
  - nạp ở 921600 baud lỗi nhiễu với CH340, nên `platformio.ini` hạ `upload_speed` xuống 460800;
  - script `firmware/tools/flash_usb.sh [giây chờ]`: chờ ESP32 cắm vào, nạp, đọc log khởi động 12 giây.
- Log khởi động: WiFi RobotArm phát được; LittleFS tự định dạng ở lần chạy đầu, lần sau gắn bình thường.
- Lúc đầu không thấy PCA9685 vì Nam chưa nối. Nam nối xong (2026-12-16): log báo "PCA9685 OK (0x40, SDA=21, SCL=22)".
- Nam thử tay thật: góc lệch khoảng 15–20° (2026-12-16). Nam muốn điều khiển bằng phím, không giới hạn góc.
- Đã làm `firmware/tools/jog.py` (chạy bằng `firmware/tools/jog.sh`): điều khiển từng khớp bằng phím qua cáp USB; lúc mở gửi `cal i lim 0 180` cho 6 khớp, `calg floor -500`, `spd 30` (chỉ trong RAM). Test `tests/tools/jog_test.py` dùng ESP32 giả qua pty, đạt.
- Nam thấy servo vai (con 1) nóng bỏng dù ít chạy: đã giải thích nguyên nhân (ép chặn cơ khí khi mở 0–180°, gánh cả tay, cuối dải xung) và cách kiểm tra.
- Nam: min/max hiện tại chưa phải giới hạn thật của tay; góc lệch 15–20°. Nam cần chương trình cấp xung liên tục để tìm góc thật; chương trình chỉ để test (2026-12-16).
- Firmware thêm lệnh `pw <servo> <µs>` (400–2600 µs): xuất xung thô, bỏ qua đổi góc và bộ bù; `pw <servo> 0` hoặc lệnh chuyển động bất kỳ thì thoát êm (đổi xung ra góc theo dải hiện tại). `?` có thêm "xung tho". Đã nạp và thử trên ESP32 thật: từ chối kênh sai, xung ngoài dải.
- `jog.py` thêm chế độ xung (X), ghi 2 điểm đo (M), tính và áp dụng dải xung (A), lưu (S, trả giới hạn và mặt bàn về như cũ trước khi lưu). Test ESP32 giả đạt.
- Cổng USB của ESP32 đổi tên theo cổng cắm (`usbserial-110`, `usbserial-10`); script tự tìm.
- Nam đổi cách thử: mỗi lần cắm 1 servo vào chân cuối của PCA9685 (kênh 15). Firmware thêm lệnh `pc <kênh 0–15> <µs>` (0 = tắt; dừng khẩn cấp cũng tắt kênh này). `jog.sh --kenh 15`: cấp xung, đo 2 điểm, tính dải, lưu dải vào khớp Nam chọn. Đã nạp; ESP32 thật từ chối kênh 16 và xung 9000. Test ESP32 giả đạt.
- Đo servo MG996R trong đế tím (Nam gọi "động cơ 2", 2026-12-16): ở 1795 µs sừng song song với thân, ở 600 µs vuông góc, tức 90° trong 1195 µs = 13,3 µs/độ (dải mặc định chỉ 10,6 µs/độ, nên lệnh 0→90° chỉ quay khoảng 71°). Dải tính ra 305–2695 µs (90° = 1500 µs). Trong 500–2500 µs servo này quay được khoảng 150°.
- `jog.py` đổi cách tính dải: chỉ dùng hiệu góc giữa 2 điểm (ra µs/độ), đặt 90° ở 1500 µs. Lý do: góc tuyệt đối của sừng tuỳ cách gắn sừng, không đo được. Hai điểm cùng xung thì báo lỗi rõ; bấm M lại ở cùng xung thì ghi đè.
- Servo này ở 2370 µs chưa tới kịch trên. Nam muốn thử tới 2700 nên giới hạn xung thô nới từ 2600 lên 2800 µs (`RAW_MAX_US` trong `config.h`, `US_MAX` trong `jog.py`). Đã nạp; ESP32 báo "Xung phai trong 400-2800 us" khi gửi 2900.
- 2026-12-17: khớp 2 (vai) đã lắp vào tay, cắm thử ở kênh 15: cánh tay dựng đứng ở 1750 µs (Nam sửa lại; lúc đầu báo 1700). Trong `kinematics.h`, góc khớp vai 0° = cánh tay trên nằm ngang chĩa ra trước, 90° = dựng đứng (`joint = dir × (servo − zero)`). Việc tiếp: đo xung lúc nằm ngang, tính dải xung, rồi đặt `calg kin 0 <zero> <dir>` cho khớp vai.
- Khớp vai (Nam xác nhận 2026-12-17): 1750 µs dựng đứng, 550 µs nằm ngang chĩa ra PHÍA TRƯỚC (giảm từ 90° về 0° là duỗi ra với vật ở xa). Lúc đầu mình hiểu nhầm 550 là phía sau. 13,3 µs/độ. Góc lệnh 90° = 1750 µs như Nam muốn, nên dải vai là 550–2950 µs; điểm 0 động học = 0, chiều = +1 (trùng số gốc trong config.h), nên góc lệnh = góc thật (0° ngang trước, 90° đứng). Kịch dưới dùng được 500 µs (khoảng −4°), kịch trên 1800 µs (khoảng 94°): trên 90° là ngả ra sau, Nam không cần ngả sau. Nam chốt (2026-12-17): 90° = 1730 µs. Lấy 0° = 550 µs, nên 13,1 µs/độ, dải vai 550–2910 µs, giới hạn 0–90°. Không cần xoay khâu.
- Sửa để làm được việc trên: `setPulse` cho dải tới 3000 µs (`CAL_PULSE_MAX_US`); `angleToUs` kẹp xung ra servo trong 400–2800 µs (`RAW_MIN_US`/`RAW_MAX_US`); bản mô phỏng web cũng cho tới 3000; `jog.py` lấy đúng góc Nam gõ khi bấm M làm góc lệnh (bỏ cách đặt 90° ở 1500 µs). Thêm test kẹp xung vào `pca_test`. Test host, tools, web đều đạt (2026-12-17).
- Nam bảo chưa sửa gì vào ESP32 (2026-12-17): Nam tự đo, xong sẽ gửi góc / xung đã chốt cho từng khớp. Đã huỷ tác vụ nạp và lưu dải vai. ESP32 vẫn chạy firmware cũ (xung thô tối đa 2800, chưa có kẹp xung 400–2800 khi điều khiển theo góc, dải tối đa 2700). Code mới đã build và test, chưa nạp. Vai đo được: dựng đứng 1750 µs, nằm ngang phía sau 550 µs, Nam coi 500 µs là kịch dưới dùng được. Kịch trên của khớp 2 là 1800 µs (Nam báo 2026-12-17), nên tầm dùng 500–1800 µs, khoảng 97°. 550 µs là nằm ngang phía TRƯỚC (Nam xác nhận).
- Khớp 3 (khuỷu), 2026-12-17: servo chỉ đẩy được một chiều; chiều kia không chạy, không giữ (tay xoay được), bấm 1500 µs không về giữa. Thử ở chân 15 và 14 đều như nhau, nên chân cắm và firmware không lỗi. Kết luận: servo khớp 3 hỏng mạch đảo chiều (nghi do bị gồng nóng trước đó). Cần thay MG996R mới rồi mới đo được khớp 3.
- 2026-12-19: Nam có servo MG996R mới cho khớp 3, bắt đầu thử ở kênh 15 (`firmware/tools/jog.sh --kenh 15`). Cần đo: xung lúc cẳng tay thẳng hàng với cánh tay trên (góc lệnh 90°), lúc gập vuông góc về phía trước (0°), kịch hai đầu. Công cụ chỉ tính dải khi xung tăng thì góc tăng; nếu ngược chiều thì Nam gửi số, mình tính dải ngược như khớp đế.
- Đo khớp 3 servo mới (Nam, 2026-12-19): 400 µs = cẳng tay (khâu khớp 3) vuông góc với khâu vai (Nam sửa "khuỷu" thành "vai"); chưa rõ gập về phía trước hay phía sau. Nam chốt: 400 µs là kịch gập (min) của khớp 3; max 1500 µs = khớp 2 và 3 thẳng hàng. Tức 90° trong 1100 µs = 12,2 µs/độ. Nếu gập về phía trước: góc lệnh 0° = 400 µs, 90° = 1500 µs, dải 400–2600 µs, giới hạn 0–90° (khớp với ELBOW_ZERO 90, DIR +1). Chờ Nam xác nhận chiều gập rồi mới sửa config.h.
- Đế rung mạnh khi gánh tay, chạy nguồn tổ ong (2026-12-19). Rút nguồn tổ ong thì servo ăn điện USB qua ESP32 (4,4 V) và không rung. Nam vặn hoặc đo lại nguồn ở PCA được 5,2 V, sau đó cắm điện chạy mượt. Nghi lúc trước nguồn thấp hoặc ốc lỏng, tụt áp khi servo kéo dòng. Nếu rung lại: đo điện áp ở PCA lúc đang rung.
- Đưa số 3 khớp vào firmware và nạp (2026-12-19, Nam: "code lại các thông số của 3 khớp lên web"): khuỷu 0–90°, xung 0° = 400 µs (gập vuông góc), 90° = 1500 µs (thẳng hàng), dải 400–2600 µs. Giả định gập về PHÍA TRƯỚC (Nam chưa trả lời; nếu là phía sau thì đổi chiều bằng `calg kin 1 90 -1`). Thêm `CAL_REV` trong config.h (đang là 2): hiệu chỉnh cũ trong flash khác số này thì bỏ, dùng số trong config.h; đổi số đo trong config.h thì tăng `CAL_REV`. Nạp lúc servo có điện: ESP32 khởi động lại kiểu ấm nên servo giữ nguyên chỗ, không giật. ESP32 báo đúng: đế [10..180] 2930–400, vai [0..90] 550–2910, khuỷu [0..90] 400–2600. Tầm với `go` với khuỷu mới: 151/216 điểm thử, khoảng 140–224 mm. Sửa test cho không phụ thuộc giới hạn khuỷu: kin_test (mục IK), comp_test 3b, web newfeat E, comp B tự đặt khuỷu 15–165°. Chương trình tìm tư thế `firmware/tools/tu_the.sh` (`jog.py --tu-the`): giữ giới hạn và chặn mặt bàn; P lưu tư thế khởi động (park), H lưu Home, K/O chạy thử. `?` của firmware in thêm home/park. Test host, tools, web đạt.
- Tư thế khởi động (park) Nam đang đọc từng khớp (2026-12-19): đế 90° (chính giữa, 1665 µs, trùng số đang có); vai 1500 µs (Nam đổi từ 65°; theo dải vai 550–2910 µs là góc lệnh 72°, 1494 µs, nghiêng ra trước khoảng 18° so với dựng đứng); khuỷu 820 µs = vuông góc = góc lệnh 34° (816 µs). Kiểm tra với vai 72°: đầu kẹp cách bàn khoảng 82 mm (giới hạn 10 mm), hợp lệ. Chờ các khớp còn lại rồi mới sửa `PARK_DEFAULTS` trong config.h.
- Đã nạp (2026-12-19, Nam: "nạp hết dữ liệu lên web", "cả khoảng hoạt động của xung"): khuỷu 0–124° (400–1916 µs, thẳng hàng 1920), `ELBOW_ZERO` 124,4, `CAL_REV` 3; `PARK_DEFAULTS` = {90, 72, 34, 90, 90, 75} (đế 90 = 1665 µs, vai 72 ≈ 1500 µs, khuỷu 34 ≈ 820 µs; 3 khớp chưa lắp giữ số cũ); bản sửa khởi động ấm. Khoảng xung hoạt động: đế 2789→400 µs (10–180°), vai 550→1730 µs (0–90°), khuỷu 400→1916 µs (0–124°). ESP32 báo đúng sau khi nạp. Home vẫn là số tạm 90/90/90/90/90/75. pca_test, comp_test 10 đổi: bật nguồn nguội so với park (không còn so với home).
- Lỗi khởi động ấm (Nam báo 2026-12-19 "khuỷu chưa đi được 90 độ"): sau khi đổi hiệu chỉnh, xung cũ của khuỷu ra góc > 90° nên firmware ép số về 90° nhưng không xuất lại xung; lệnh 90° không làm gì vì firmware tưởng đã tới. Sửa (đã build, test host đạt, CHƯA nạp): `servoStartup` không ép góc đọc lại; `setup` đặt đích trong giới hạn và chạy êm về đó, log "... ngoai gioi han -> cham ve N do". Test mới pca_test 3b. Tạm thời: chỉnh khuỷu sang góc khác rồi về 90.
- `jog.sh --kenh N` khi kênh N thuộc một khớp (vd kênh 2 = khuỷu, Nam dùng để tìm lại dải xung 2026-12-19): dùng `pw <khớp> <µs>` thay `pc`, bắt đầu ở xung khớp đang giữ, góc ước tính theo dải của khớp; Q thì kéo xung từ từ về trong giới hạn rồi `pw <khớp> 0` (khớp giữ nguyên, không rơi). Kênh không thuộc khớp nào vẫn như cũ. Test jog_test thêm phần kênh 2, đạt.
- Khớp 3 đo lại (Nam, 2026-12-19): giờ 400 µs không còn là vuông góc, Nam gập sâu hơn một chút. Thẳng hàng = 1920 µs, vuông góc khoảng 820 µs (Nam báo). Đã sửa code (chưa nạp): dải 400–2600 µs giữ nguyên, giới hạn 0–124°, `ELBOW_ZERO` = 124,4 (góc lệnh lúc thẳng hàng), `CAL_REV` = 3. Tầm với `go`: 171/216 điểm, 121–224 mm. kin_test, comp_test tự đặt điểm 0 chuẩn (khuỷu 90) khi chạy. Web test: `sim.sh` đặt điểm 0 chuẩn (0/90/90, chiều +1) cho trang test; harness phần IK tự đặt khuỷu 15–165° rồi trả lại. Test host và web đạt. Nếu vẫn 12,2 µs/độ thì vuông góc ở khoảng 820 µs và 400 µs là gập khoảng 125°. Nếu 400 µs gập quá 90° thì đổi điểm 0 động học khuỷu (`ELBOW_ZERO` = góc lệnh lúc thẳng hàng), góc lệnh 0° = 400 µs = gập sâu nhất.
- Khớp 1 (đế), Nam đo 2026-12-17: 1665 µs = thẳng trước mặt (90°); 400 µs = quay phải đúng 90°, Nam gọi là 180°; 2800 µs = quay trái, khoảng 10°. Từ 2 điểm chuẩn: 14,06 µs/độ, 0° ở 2930 µs, 180° ở 400 µs; kiểm tra 2800 µs ra 9,3°, khớp với Nam ước khoảng 10°. Quy ước của Nam: tăng góc = quay sang phải, nhưng tăng xung = quay sang trái, nên góc lệnh tăng khi xung giảm. Firmware hiện bắt xung 0° < xung 180° (`setPulse`: b − a ≥ 200), nên phải cho phép dải ngược (xung 0° = 2930, 180° = 400) khi áp dụng. Tầm dùng: khoảng 9°–180° (400 µs là giới hạn xung thô, kịch thật có thể xa hơn).
- Đưa số khớp 1, 2 vào `config.h` (2026-12-17, Nam bảo): đế 10–180°, xung 0° = 2930 / 180° = 400 µs (dải ngược); vai 0–90°, xung 550–2910 µs. Home/park giữ 90 (số tạm). Firmware cho phép dải xung ngược (`setPulse` dùng |b − a| ≥ 200, trong 300–3000 µs), trang web Hiệu chỉnh hiện Dải âm. Sửa test cho không phụ thuộc cấu hình tay: pca/motion dùng tư thế vai 60°, đọc giới hạn từ cấu hình; comp 3b và test web tự đặt vai 500–2400 µs, 15–165° khi thử. Test host, tools, web đều đạt. Đã nạp (2026-12-17). NHƯNG ESP32 có bộ hiệu chỉnh cũ đã lưu ("Hieu chinh: doc tu flash"): đế 500–2400 µs 0–180°, vai 305–2695 µs 15–165° (do Nam bấm S lúc đo hôm trước), đè lên số trong code. CHƯA gửi số mới: cần Nam tắt nguồn 5V servo rồi gửi `cal 0 pul 2930 400`, `cal 0 lim 10 180`, `cal 1 pul 550 2910`, `cal 1 lim 0 90`, `cal_save` (gửi lúc có điện thì servo nhảy khoảng 15–17°). Nam chuyển sang vision trước.
- Có thể gỡ lệnh `pw`, `pc` sau khi hiệu chỉnh xong nếu Nam muốn.
- Việc tiếp theo: Nam chạy `firmware/tools/jog.sh`, đưa từng khớp tới đúng vị trí thật (ví dụ thẳng đứng, nằm ngang), ghi lại góc lệnh. Từ số đó chỉnh Tâm / Dải xung và điểm 0 trong tab Hiệu chỉnh để hết lệch 15–20°.

## Vision điều khiển đế (2026-12-20, Nam: "điều khiển mỗi khớp xoay thôi (servo 1), thấy vật ở đâu thì quay sang đúng tâm vật, vật hoặc vật trên khay đều được")
- Chưa dùng 4 mã để đổi ra mm vì mã đang ở vị trí thử. Hiệu chỉnh bằng 2 lần bấm trên trang vision (thẻ "Điều khiển đế (servo 1)"): (1) tâm trục xoay đế, (2) một điểm trên cánh tay; lúc bấm (2) app đọc góc đế hiện tại từ ESP32 (lệnh `?`). Góc tới điểm bất kỳ = góc lúc hiệu chỉnh − góc lệch (lệch sang trái màn hình, nhìn từ trên xuống, thì góc nhỏ đi, đúng quy ước đế: phải = góc lớn). Ô "Đảo chiều" nếu camera lật.
- `vision/basectl.py` (`base_angle`, `BaseFollow`): "Theo vật" bật thì quay đế tới tâm mặt trên của vật đã khoá (số nhỏ nhất, hoặc vật bấm chọn), gửi `s0 <góc>` qua cáp USB (`Arm.send`), kẹp trong giới hạn đế, bỏ qua lệch < 1,5°, tối đa 4 lệnh/giây; nút "Bấm vào ảnh để quay tới" để thử. Vẽ tâm trục, đường tới vật, "de -> N do".
- `vision/arm.py`: thêm `send` (lệnh thô) và `angles` (đọc góc/giới hạn từ `?`). API `/api/base?act=axis|dir|go|follow|flip|target`. `/api/state` có `base`.
- Test mới `basectl_test.py` (góc thẳng/trái/phải/đảo, theo vật khoá, ngưỡng 1,5°, giãn 0,25 s, chọn vật, kẹp giới hạn, không có ESP32 thì báo lỗi), arm_test thêm đọc góc/gửi thô. 21 test vision đạt.

## Điều khiển tay từ chương trình (2026-12-17, Nam: "ừ code dần phần điều khiển của cái đó đi")
- Firmware (đã nạp bằng cáp 2026-12-19, khởi động OK, PCA9685 OK; hiệu chỉnh vẫn đọc từ flash = số cũ):
  - Lệnh có số hiệu `#<số> <lệnh>` cho `go`, `grip`, `home`, `park`, `estop`, `resume`. ESP32 trả `@{"id":N,"st":"ack|done|err","msg":...}` qua cáp USB, `{"res":{...}}` qua WebSocket (trang web bỏ qua). ack = đã nhận và bắt đầu chạy, done = tới nơi, err = lỗi kèm lý do. Lệnh mới, điều khiển tay, phát lại hay dừng khẩn cấp chen vào thì lệnh đang chờ báo err.
  - `go x y z [góc kẹp|a] [xoay]`: x ra trước, y sang trái, z tính từ mặt bàn (mm); đích là tâm kẹp (cách khớp gập cổ tay 103 mm). Không ghi góc kẹp (hoặc `a`) thì tự chọn góc gần −90° (chĩa thẳng xuống) nhất trong −110…−40° (`GO_PITCH_MIN/MAX`) mà tới được; ack báo "goc kep N". Lỗi: sai cú pháp / nan, ngoài tầm với, vượt giới hạn khớp, quá thấp (đầu kẹp chạm bàn), đường đi chạm bàn.
  - `grip 0-100`: % độ mở giữa min và max của kẹp.
  - Sửa lỗi `nan`: `cal`, `calg`, `mv`, `ik`, `go` từ chối số không hợp lệ.
- Tầm với theo giới hạn khớp hiện tại (khuỷu 15–165°, gập cổ tay 10–170°, số tạm): kẹp chĩa thẳng xuống thì không tới được điểm nào ở z 35–65 mm; tự chọn góc thì với được vật cách trục đế khoảng 170–225 mm (thẳng trước, z 50: 167–298 mm). Thay servo khớp 3 và đo giới hạn thật thì tầm với sẽ đổi.
- Python `vision/arm.py` (chỉ thư viện chuẩn, venv không có pyserial): `Arm().go(x, y, z, pitch=None, roll=None)` trả góc kẹp đã dùng; `grip`, `home`, `park`, `estop`, `resume`; chờ done, lỗi thì `ArmError`. Chạy tay: `venv/bin/python vision/arm.py go 200 0 50`.
- Test mới: `tests/host/go_test.cpp` (đọc lệnh, sai lệch vị trí ≤ 3,2 mm, các lỗi, chiều đế, xoay cổ tay) và `tests/vision/arm_test.py` (ESP32 giả: cú pháp, chờ xong, bỏ qua phản hồi lệnh khác, lỗi, hết giờ, rút cáp).
- Việc tiếp: nạp firmware khi Nam thử tay; gửi hiệu chỉnh khớp 1–2 khi tắt nguồn servo; thay servo khớp 3; nối vision → `go` (đổi pixel ra mm).

## Vision, bước 1: xong phần code, chờ thử với vật thật

Đã xong:
- Nam cho cài: `venv/` có OpenCV 5.1.0, numpy 2.0.2 (Python 3.9.6). Chạy vision bằng `venv/bin/python`.
- Nam chốt: dùng OpenCV cổ điển, YOLO để dự phòng. Yêu cầu coi như đã đủ để làm bước 1.
- Đã viết:
  - `vision/seg.py`: tách vật tối khỏi giấy trắng (chia cho nền ước lượng, ngưỡng tỉ lệ `thr`, lấp đốm bóng bằng bao lồi, bỏ vùng chạm mép ảnh);
  - `vision/app.py`: đọc camera (chọn camera, nhớ trong `vision/config.json`), phát khung ảnh vision qua http://localhost:8765 (`/stream.mjpg`, `/api/state`, `/api/set`, `/api/cameras`), chạy thử bằng ảnh tĩnh với `--image`;
  - `vision/web.html`: trang khung ảnh vision: chọn camera, thanh ngưỡng, xem ảnh / mặt nạ, bảng vật;
  - `tests/vision/seg_test.py`: test tách vật trên ảnh giả lập.

Đã sửa (2026-12-12):
- Lỗi ngưỡng 0.7: viền tối quanh giấy tạo vòng kín, `RETR_EXTERNAL` chỉ lấy vòng ngoài nên mất hết vật bên trong. Giờ xoá các vùng chạm mép ảnh trước (`clear_border` trong `seg.py`), test đạt cả 3 ngưỡng.
- `./tests/run_all.sh vision` chạy các test trong `tests/vision/`.
- Chạy thử app bằng ảnh giả (`--image`): trang hiện đủ khung ảnh, 5 vật khoanh đúng, bảng vật, chọn camera, chế độ mặt nạ. Đã chụp màn hình kiểm tra. Sửa khung ảnh bị kéo dài thừa dải đen. Chạy bằng ảnh tĩnh thì không ghi `config.json`.
- README có mục **Vision** (cách chạy, quyền camera).

Còn lại của bước 1:
- Camera Mac: Nam đã cấp quyền (2026-12-12). App mở được camera FaceTime, 1280×720, 15–30 khung/giây, trang chạy được cả trong trình duyệt của VS Code. Đã tắt app. Còn thử thật khi Nam có giấy trắng, vật tối và camera ngoài: đặt vật lên giấy, chỉnh ngưỡng xem khoanh có đúng không.
- Nam bảo làm luôn bước 2 trên ảnh giả lập, thử thật để sau (2026-12-12).

## Vision, bước 2: xong trên ảnh giả lập (2026-12-12)
Nam bảo làm bước 2 trên ảnh giả lập trong lúc chưa mang camera ngoài.

Đã xong bước 2:
- `tests/vision/synth.py`: ảnh giả lập vật nhìn xiên (mặt trên lệch khỏi chân theo hướng ra xa camera, như camera cao 55 cm sau đế), đốm bóng, khay 2 kiểu.
- `vision/shapes.py`: khớp mẫu hình học. Với mỗi họ hình (tròn, vuông, lục giác, tam giác), thử mọi góc xoay, kéo dài theo trục chính để bù mặt bên, chấm điểm bằng IoU. Quả cầu và trụ tròn: so cỡ (giữa các vật tròn, hoặc so với bán kính các vật nhiều cạnh, hoặc theo mẫu đã gán).
- `seg.py`: tinh chỉnh viền dưới pixel (phóng 4 lần quanh vật); hàn khe hẹp 9 px để đốm bóng sát mép không cắt rời vật.
- `seg.py` thêm: bỏ vùng sát (6 px) phần tối chạm mép ảnh; vùng phải có lõi thật tối (10% điểm tối nhất dưới 0.7 × ngưỡng), để mảnh nền gần ngưỡng (bàn gỗ) không thành vật.
- `vision/tray.py`: khay là vùng tối lớn (từ 15000 px) dài ít nhất 2,5 lần bề ngang. Sơ đồ ô lưu theo toạ độ của khay (dọc, ngang, chia cho chiều dài khay), nên khay xê dịch hoặc xoay vẫn ra đúng ô. Tự nhận kiểu khay theo cỡ, hoặc chọn tay.
- Test: `shape_test.py` (5 kiểu ảnh × 60 vật), `tray_test.py` (dạy ô rồi dời, xoay khay: ô lệch tối đa 0,8 px, nhận đúng kiểu khay). Cả 3 test vision đạt.
- Lưu ý: khay phải nằm trọn trên giấy trắng, chạm mép giấy thì dính vào nền tối bên ngoài và mất khay.
- `vision/dataset.py`: mẫu gán nhãn lưu ở `vision/data/`: `images/` (ảnh gốc), `labels/` (nhãn YOLO), `samples.json` (viền, tên hình), `classes.txt`. Sơ đồ ô khay ở `vision/data/trays.json`.
- `vision/draw.py`: vẽ khung ảnh: vật (xanh, tên hình; đỏ là chưa rõ), mẫu đã gán (vàng), khay và các ô (xanh lơ).
- `app.py` và `web.html`: 3 chế độ Xem / Gán nhãn vật / Dạy khay; dừng hình; bấm vật rồi chọn tên; vẽ viền bằng chuột (bấm góc, bấm đúp xong, Esc huỷ); hoàn tác; kiểm tra mẫu; chọn kiểu khay đang dùng (tự nhận / khít / rộng). Mở thẳng chế độ bằng `#label`, `#tray`.
- Test thêm: `api_test.py` (mọi lệnh của server, file ghi ra), `ui_test.py` (bấm chuột trên trang thật trong Edge chạy ngầm). `./tests/run_all.sh vision`: 5 test đạt, khoảng 17 giây.
- Tốc độ: tách vật khoảng 11 ms, nhận hình khoảng 10 ms mỗi vật, nên với 5 vật được khoảng 12 khung/giây.
- Thử 90 vật mỗi kiểu: thường, mặt bên nhiều, không mặt bên, tối + nhiễu, vật nhỏ 0.6x đều đúng 100%. Vật rất nhỏ 0.45x (camera khoảng 1,1 m): 88/90, nhầm lục giác với trụ tròn.

Thử bằng camera Mac (2026-12-12, Nam cầm vật trước mặt):
- Nam cầm lăng trụ tam giác rồi trụ vuông màu xám nhạt trước camera, phía sau là mặt, tóc, tường. Chương trình không nhận được vật, chỉ khoanh nhầm tóc người phía sau (khớp 82–87%).
- Lý do: vật xám nhạt chỉ tối hơn nền một chút (ngưỡng 0.6 không lấy); sau vật không có giấy trắng, vật dính vào tóc chạm mép khung hình; tay cầm kéo ra tới mép khung hình.
- Đã sửa sau lần thử:
  - điều kiện lõi tối đổi từ "dưới 0.7 × ngưỡng" thành "dưới ngưỡng − 0.12", vì cách cũ chặn cả vật xám khi kéo ngưỡng lên 0.8;
  - ảnh giả lập thêm vật xám (độ sáng 0.62 lần nền); ở ngưỡng 0.8 nhận đúng 60/60;
  - chỉ gọi tên hình khi khớp từ 90% (trước là 80%). Vật trong ảnh giả lập khớp 94–100%, mảng tóc 67–88%, nên vùng lạ giờ hiện đỏ "Chưa rõ". Chỉnh lại mức này sau khi thử vật thật;
  - `app.py` thêm `--config <file>`; test dùng file cài đặt riêng, không đọc cài đặt của Nam.
- Cài đặt của Nam đang để Diện tích nhỏ nhất 4400 px (kéo lúc thử). Khi camera nhìn từ trên xuống, vật nhỏ chỉ khoảng 2000 px sẽ bị bỏ, nên kéo về khoảng 400.
- Nam chốt: vật thật màu xám (2026-12-12). Đã chỉnh cho vật xám:
  - ngưỡng mặc định đổi từ 0.6 sang 0.8 (trong `app.py` và trong `vision/config.json` của Nam);
  - thử vật xám trên ảnh giả lập: ngưỡng 0.8 hợp nhất. Vật sáng tới 0.7 lần nền vẫn nhận đúng, cả khi ảnh tối và nhiễu; ngưỡng 0.85 sót vật khi ảnh tối; ngưỡng 0.7 sót vật xám nhạt; vật sáng 0.78 lần nền thì ngưỡng nào cũng sót;
  - vật của Nam nhìn ảnh ước khoảng 0.6–0.7 lần nền, nằm trong vùng an toàn. Phải đo lại khi có giấy trắng thật;
  - test thêm vật xám: thường, mặt bên nhiều, tối + nhiễu, xám nhạt, vật nhỏ, và vật xám cùng khay đen. Quả cầu xám trong ảnh giả lập có đổ bóng như thật;
  - rủi ro: ngưỡng cao thì bóng đổ đậm cạnh vật có thể bị tính vào vật. Nên dùng đèn trần hoặc ánh sáng đều, tránh đèn bàn chiếu xiên. Xem "Mặt nạ" để kiểm tra.

Thử lần 2 bằng camera Mac (2026-12-12): vẫn cầm tay trước mặt. Chương trình không ra "tròn" cho vật tròn, và cứ khoanh các vùng khác ngoài 5 vật (tóc, áo, mặt). Lý do:
- tay cầm vật: ở ngưỡng 0.8 da tay cũng thành vùng tối, nối vật ra mép khung hình nên bị bỏ; ngón tay che làm méo hình;
- camera nhìn ngang vào người: mọi vùng tối không chạm mép đều bị coi là vật. Bố trí thật chỉ có giấy trắng, và khung làm việc sẽ bỏ hết những gì bên ngoài khung.
Cách thử đúng khi chưa có camera ngoài: đặt 5 vật đứng trên giấy trắng, chụp ảnh bằng điện thoại từ trên xuống (cao khoảng 40–50 cm, hơi xiên giống camera thật), dán ảnh vào chat. Chạy `venv/bin/python vision/app.py --image <ảnh>`: app tự thu ảnh lớn về rộng 1280 px (`fit_width`), giống camera.

Việc tiếp theo của vision:
1. Khi Nam có camera ngoài, giấy trắng, vật và khay: thử bước 1 và 2 trên đồ thật: chỉnh ngưỡng, gán nhãn 5–10 mẫu mỗi hình, bấm Kiểm tra mẫu, dạy ô cho từng kiểu khay.
2. Bước 3: khung làm việc (chờ Nam chốt chi tiết), rồi đổi pixel ra mm bằng hiệu chỉnh tay–camera 4 điểm. Không dùng mã ArUco.
3. Chỗ gắp: tâm đang báo là tâm cả hình (giữa mặt trên và chân vật). Bước 3 phải tính ra tâm chân vật trên mặt bàn, vì camera nhìn xiên.
4. Hướng xoay của ô khay: dạy khay mới lưu tâm ô, chưa lưu ô xoay bao nhiêu độ. Khay khít cần biết để xoay vật cho khớp ô.

## Camera USB (2026-12-17)
- Nam cắm camera USB qua hub: macOS thấy "Camera USB" (chip Jieli 0x4c4a:0x4a55, UVC, 1920×1080). Ở cổng hub đầu tiên camera bị lỗi đường truyền rồi mất kết nối; cổng khác thì chạy.
- App lúc đầu không tìm thấy vì camera USB cần khoảng 0,4 giây mới có khung đầu tiên, mà `probe()` chỉ đọc 1 lần. Đã sửa: thử đọc tới 2 giây (`PROBE_WAIT_S`). Giờ thấy camera 0 (1280×720) và camera 1 (1920×1080).

## Tối ưu vision (2026-12-17, Nam: "tối ưu phần vision trước rồi hãy điều khiển")
Kế hoạch, làm theo thứ tự:
1. Ô khay cố định khi khay nằm trong nền (dạy bằng chuột theo vị trí trên ảnh).
2. Theo dõi vật qua các khung (số thứ tự cố định, bỏ phiếu tên, cần 3 khung liên tiếp mới hiện).
3. Nền tự thích nghi chậm ở chỗ không có vật.
4. Giảm CPU: tách ở ảnh 1/2, tinh chỉnh viền ở ảnh gốc quanh vật; không khớp mẫu lại khi vật đứng yên.
Đã xong cả 4 việc (2026-12-17):
- (1) Ô khay cố định: không thấy khay (khay nằm trong nền, hoặc chế độ YOLO) thì bấm ô ở chế độ Dạy khay sẽ lưu vị trí trên ảnh (`teach_fixed`, `trays.json` mục `fixed`); `locate_fixed` trả về các ô (tự chọn kiểu khay dạy gần nhất, hoặc theo kiểu Nam chọn). Ảnh vẽ chấm ô và chữ "(co dinh)"; trang ghi "Khay cố định… dời camera hay dời khay thì phải dạy lại". Test tray và api đạt.
- (2) Theo dõi vật (`vision/track.py`): ghép theo tâm gần nhất trong cổng max(25 px, 0,5 × cỡ) và cỡ chênh ≤ 1,6 lần; cần 3 khung liên tiếp mới hiện; mất tới 6 khung vẫn giữ số; tên = đa số 15 khung gần nhất (bỏ phiếu "chưa rõ"). Số thứ tự cố định trên ảnh, bảng, bảng chọn. Dừng hình thì dùng kết quả gốc. Reset khi học lại nền, đổi camera, đổi cách tách. `track_test.py`: 3 vật, 20% khung sai tên, 10% mất, 15% có đốm nhiễu: 20 bộ ngẫu nhiên đều đúng.
- (3) Nền tự thích nghi (`Background.adapt`, cấu hình `bg_adapt`): mỗi 8 khung trộn 15% khung hiện tại vào nền ở chỗ không có vật (cách vùng điểm > 0,5 ít nhất khoảng 32 px), tức khoảng 5 giây theo kịp ánh sáng; không thích nghi khi đang báo camera dời; học lại nền thì xoá. Test: ánh sáng đổi dần không đều (trái −40%, phải +10%), 3 vật nằm yên 120 khung: không thích nghi đúng 2/3, có thích nghi đúng 3/3, không thừa.
- (4) Giảm CPU (đo trên khung 1280×720, 5 vật): trước khoảng 137 ms/khung (so nền 57, tách 11, khớp mẫu 48, thích nghi 152 ms mỗi 8 khung), sau khoảng 54 ms/khung (tách + thích nghi 47, khớp mẫu 2, vẽ + JPEG 5), nhanh khoảng 2,5 lần.
  - `bg.py`: mô hình nền ở ảnh 1/2 (`SCALE = 2`); so nền ở ảnh 1/2; `score_crop` tính lại ở ảnh gốc quanh từng vật (dùng cùng hệ số bù sáng) để tinh chỉnh viền; `detect()` gói cả hai. Nền gốc `acc` vẫn ở ảnh gốc để thích nghi; chỉ dựng lại mô hình 1/2.
  - `seg.extract(..., scale, crop, full_shape)`: tách ở ảnh nhỏ, tinh chỉnh ở ảnh gốc (`refine_scaled`, nới vùng 4×scale và nở mặt nạ để không mất đỉnh nhọn); khe hàn thu theo tỉ lệ.
  - Khớp mẫu: `classify` dùng lại `_fits` nếu có; app `reuse_fits` chép `_fits` khi tâm lệch < 0,8 px và diện tích đổi < 2% so với khung trước.
  - Test: các trường hợp trừ nền vẫn đúng 21/21; vật đứng yên dùng lại 20/20 lần, tên không đổi. 7 test vision đạt.

## Tăng độ chính xác (2026-12-17, Nam: "ok làm 12 đi")
- (1) Ảnh 1920×1080: mặc định và `vision/config.json` của Nam đổi sang 1920×1080. Ngưỡng pixel tự co giãn theo độ rộng ảnh, so với 1280 (`REF_W`): diện tích nhỏ nhất và cỡ khay × k², cỡ quả cầu × k; ngưỡng cầu học từ mẫu chuẩn hoá theo cỡ ảnh của mẫu. Trừ nền so ở 1/3 khi ảnh rộng (`pick_scale`). Test ảnh 1920×1080: đúng 21/21, tách vật khoảng 17 ms/khung.
- (2) Làm mượt trong `track.py`: tâm = trung bình 6 khung gần nhất, bỏ lịch sử khi vật dời > 3 px (không trễ khi di chuyển); góc lấy trung bình vòng theo chu kỳ (vuông 90°, lục giác 60°, tam giác 120°). Test: tâm rung 0,8 px còn 0,26 px; vật đi 12 px/khung trễ 0 px; góc 89,5°/0,5° ra 0°.
- 7 test vision đạt.
- Còn lại để chính xác hơn: sửa méo ống kính (cần camera USB + bàn cờ in), đổi sang mm và chỗ gắp (cần tay máy), YOLO-seg (cần ảnh vật thật).

## Phân biệt vật (2026-12-17, Nam: "focus vào vision phân biệt vật đã")
- Bộ đo `tests/vision/bench_shapes.py` (chạy riêng, khoảng 15 phút): 14 ca khó. Ban đầu 98,5% trên 8 ca cũ; lỗi chỉ ở vật rất nhỏ (cỡ 0,45–0,6; vật thật ở 1920×1080 khoảng cỡ 1,5).
- Tách vật dính nhau (`seg.split_parts`): tìm 2 chỗ thắt sâu (convexity defects ≥ 0,12 × căn diện tích), cắt theo đường nối, đệ quy 2 tầng; tinh chỉnh viền không lấn sang phần bên cạnh. Khớp mẫu cho phần bị cắt tính cả phần bị che (cắt mẫu theo nửa mặt phẳng, thử dời 0–0,4 và phóng 1–1,4). Phần bị che chỉ được gọi tên khi hơn hình thứ hai ≥ 0,02, nếu không thì "Chưa rõ (bị che)" (an toàn: tay gắp vật rõ trước). Vật sát nhau: 78% → 77–85%, sai tên 5 → 0; chạm hẳn: 56% → 60–70%, sai tên 5 → 1 (phần còn lại là "Chưa rõ").
- Quả cầu / trụ tròn khi chỉ có 1 vật tròn: thêm dấu hiệu đổ bóng (`shapes.shading`: độ biến đổi sáng tối bên trong / tương phản với nền; cầu 0,11–0,47, đỉnh trụ 0,01–0,04, ngưỡng 0,07), dùng sau các quy tắc độ kéo dài và so cỡ. Nhìn xiên: 85% → 100%; nhìn thẳng: 80% → 90%.
- Lục giác / trụ tròn / trụ vuông nhìn rất xiên: khi 2 hình đứng đầu chênh < 0,03 và bán kính ≥ 20 px thì tìm mặt trên (`top_face`: vùng giữa các biên Sobel và 2 nhóm sáng/tối Otsu, khớp mẫu không kéo dài) để phân xử. Cỡ thật: 118/120 → 120/120 ở cả 2 cặp. Vật nhỏ không phân xử (dưới độ phân giải).
- Trang ghi "(bị che)" cạnh tên vật. Test mới `discrim_test.py`. 8 test vision đạt.

## YOLO-seg (2026-12-17, Nam duyệt, đang làm)
- Nam: "lên luôn yolo seg đi", cho cài PyTorch + ultralytics vào `venv/`.
- Kế hoạch:
  1. Cài ultralytics, kiểm tra PyTorch chạy được trên GPU của Mac (MPS).
  2. Dữ liệu: nhãn lưu dạng YOLO-seg (đa giác viền vật). Nút "Lưu cả ảnh": lưu mọi vật mà chương trình hiện tại (trừ nền + khớp mẫu) tự nhận; Nam bấm vào vật sai để sửa tên. Lưu được cả ảnh trống (không có vật).
  3. `vision/train_yolo.py`: chia train/val, tạo data.yaml, huấn luyện yolo11n-seg trên MPS, chép model ra `vision/models/`.
  4. Thử cả quy trình trên ảnh giả lập trước (huấn luyện ngắn), rồi Nam chụp ảnh thật để huấn luyện thật.
  5. App thêm cách tách vật "YOLO-seg": mặt nạ → viền → tên hình, độ tin; góc xoay vẫn tính bằng khớp mẫu.
- Đã xong (2026-12-17):
  - Cài ultralytics 8.4.243, torch 2.8.0, torchvision 0.23.0; venv 565 MB. Ultralytics hạ OpenCV 5.1 → 4.11.0.86 và numpy 2.0.2 → 1.26.4; 6 test vision vẫn đạt. Mac M2 8 GB, PyTorch chạy trên GPU (MPS).
  - `dataset.py`: nhãn YOLO-seg (lớp + đa giác chuẩn hoá); `add_frame` lưu cả ảnh với mọi vật đã nhận tên; lưu được ảnh trống; `remove_at` xoá nhãn ở chỗ bấm; `samples.json` dạng {samples, empty} (đọc được dạng cũ); `counts` có số ảnh.
  - App: `POST /api/label_all` (Lưu cả ảnh); nhãn "none" = không phải vật; bỏ dừng hình thì xoá mã ảnh đã dừng (trước đó "Lưu cả ảnh" ghi đè ảnh cũ).
  - Web: nút "Lưu cả ảnh", lựa chọn "Không phải vật", dòng số ảnh.
  - `vision/train_yolo.py`: chia 85/15, data.yaml, huấn luyện yolo11n-seg trên MPS, chép best.pt ra `vision/models/shapes-seg.pt`.
  - `vision/yolo_seg.py`: chạy model, mặt nạ → bao lồi → vật (tên, độ tin, góc xoay bằng khớp mẫu).
  - App: chế độ tách "yolo" (`seg_mode`), `yolo_conf` 0.5, tải model ở luồng riêng khi chọn chế độ, `--model`. Web: lựa chọn YOLO-seg, thanh "Độ tin tối thiểu", dòng trạng thái model.
  - Chạy thử `yolo_check.py 160 40` (2026-12-17): tự gán nhãn và huấn luyện chạy được; khoảng 53 giây mỗi vòng trên M2 (160 ảnh, có camera chạy song song). Dừng ở vòng 13/40 vì máy lag (8 GB RAM, dùng 10 GB bộ nhớ ảo). Huấn luyện nên chạy lúc không dùng máy, giảm vòng hoặc cỡ ảnh, hoặc dùng Google Colab.
  - `tests/vision/yolo_check.py` (chạy riêng, không nằm trong run_all vì lâu): ảnh giả lập → tự gán nhãn bằng trừ nền → huấn luyện → đo trên ảnh mới.

## Trừ nền (2026-12-17, Nam duyệt)
- Thử camera USB nhìn từ trên: vật lên hình gần như trắng, sáng hơn nền gỗ; cách cũ (vật tối trên nền sáng) bắt nhầm bóng đổ thành "trụ vuông". Nền thật chưa chốt màu (chắc là trắng), vật khác màu nền.
- Nam chọn: camera bật lên học nền khoảng 10 giây (khung trống), rồi tách vật theo độ khác nền.
- `vision/bg.py`: học nền 10 s, 20 ảnh, lấy trung vị (tay lướt qua vài khung không bị ghi vào nền); độ nhiễu từng điểm (σ của L); so màu Lab (ΔE / ngưỡng); bù camera tự chỉnh sáng và tông màu (trung vị toàn ảnh); bỏ bóng đổ khi cả 3 kênh màu tối đi cùng tỉ lệ (từ mức `shadow` tới 1, chênh giữa các kênh dưới 7%). Đổi cỡ ảnh hay đổi camera thì tự học lại.
- `seg.py`: tách phần chung `extract(score, level, core)`; cách cũ đổi sang điểm số tương đương nên kết quả không đổi; thêm `find_foreground(score)`.
- `app.py`: `seg_mode` bg (mặc định) / dark, `bg_thr` 10, `shadow` 0.7; `/api/relearn`; `--bg <ảnh nền>` để chạy thử bằng ảnh; `--image` không có `--bg` thì dùng cách cũ. Khung ảnh hiện "Đang học nền: còn X s".
- `web.html`: chọn cách tách vật, thanh "Độ khác nền", "Bỏ bóng đổ", nút "Nhận diện lại nền" (trong thẻ và ngay dưới khung camera). Theo ý Nam: bảng vàng đè lên khung ảnh "Đang nhận diện nền… còn X giây. Để trống khung làm việc." kèm thanh tiến trình; xong thì bảng xanh "Đã nhận diện nền xong, có thể đưa vật vào" 5 giây. Bỏ chữ không dấu vẽ trên ảnh.
- Test `bg_test.py`: vật xám có bóng, có khay đen trong nền, vật đỏ, vật xanh, vật trắng trên nền vân gỗ, camera tự sáng 6%: đều đúng 21/21, không thừa; nền trống 0 vật; học 10 s có tay lướt qua 3/20 khung vẫn đúng. `api_test` thêm lượt trừ nền. 6 test vision đạt.
- Thử thật (2026-12-17): Nam thấy vật chỉ nhận được vài giây rồi mất, và chỗ trống bị nhận linh tinh. Ảnh theo dõi cho thấy camera đã bị xê dịch sau khi học nền (đang chĩa sang chỗ khác). Đã sửa:
  - so mỗi điểm với khoảng min–max của nền trong vùng ±2 px (`SHIFT_PX`), nên camera rung nhẹ trên nền vân gỗ không sinh vùng nhầm;
  - đo độ khớp vân (tương quan ảnh lọc cao tần, ảnh thu 1/4) và phần khung khác nền; `moved` khi khớp vân < 0,65 (nền có vân) hoặc khác nền > 30%. App báo khi lệch liên tục 10 khung; trang hiện bảng đỏ "Camera bị xê dịch… bấm Nhận diện lại nền";
  - test: rung 1–2 px: 0 vật; có vật: khớp 0,84–0,91, không báo; camera dịch 40 px: khớp 0,23 / −0,17, có báo.
  - Camera phải gắn cố định; dời camera hay đổi đèn thì bấm Nhận diện lại nền.
  - Lỗi tranh chấp (2026-12-17): bấm Nhận diện lại nền xoá nền ngay trong luồng web, trong khi luồng camera đang dùng nền đó, nên luồng camera chết (TypeError) và đồng hồ đứng ở 10 s. Đã sửa: nút chỉ đặt cờ `relearn_req`, luồng camera tự học lại ở khung kế tiếp; `safe_step` bắt mọi lỗi, ghi ra log, báo lên trạng thái rồi chạy tiếp. Test: bấm 40 lần liên tục, app vẫn chạy, vẫn thấy đủ vật.
  - Camera USB lại mất kết nối (2026-12-17), máy chỉ còn camera FaceTime: cổng hub chập chờn, nên cắm thẳng vào Mac hoặc đổi cổng.
- Giới hạn: vật xám rất nhạt trên giấy trắng giống bóng đổ (thử 0.78 lần nền: chỉ 8/33 đúng). Vật trùng màu nền thì mọi cách đều khó.
- Khay nằm sẵn trong nền thì không bị tính là vật, nhưng cũng không được tìm ra: cần cách dạy ô khay theo vị trí cố định trên ảnh (chưa làm).

## VIỆC DỞ — làm tiếp từ đây (Nam đi ngủ 2026-12-20: "thôi mai làm")
- Vấn đề: Nam thả 2 vật vào khay mà khay vẫn báo "trống". Nguyên nhân: khay bị dời/xoay khi đang có vật → `TrayLearner` thấy tư thế khay mới nên học lại cả vùng khay vào nền, gồm luôn vật (danh sách `learned` chỉ bảo vệ khay đứng yên).
- Đã đưa Nam 2 hướng, CHỜ NAM CHỌN:
  - A (dùng ngay, không sửa code): đặt khay rỗng, chờ 3 s rồi thả vật; không dời khay khi có vật; lỡ dời thì nhấc vật ra, chờ 3 s, thả lại.
  - B (sửa code): lần đầu thấy khay RỖNG thì lưu "ảnh khay rỗng" đã duỗi thẳng (`rectify`); khay dời/xoay sang tư thế mới thì uốn ảnh mẫu đó vào nền ở chỗ mới (`cv2.warpAffine` ngược phép duỗi) thay cho `bg.absorb(frame, mask)`, nên vật trong khay vẫn tách được. Hai khay giống nhau → dùng chung một mẫu (mép ô khay khít/rộng hơi khác, có thể cần chỉnh). Test thêm vào `traylearn_test.py`: dời khay đang có vật, vật vẫn được nhận.
- ESP32 lúc đó không cắm vào Mac (chỉ thấy hub, LAN, camera) → muốn thử "Theo vật" thì cắm thẳng ESP32 vào Mac.
- Việc sau: "lưu mốc" khi đặt 4 mã đúng chỗ; đổi pixel → mm theo 4 mã + bù độ cao camera 64 cm; thử `go` trên tay thật; đo khớp 4–6; chốt tư thế home.

## Sửa lỗi vật trong khay (2026-12-20 tối, Nam gửi nhiệm vụ "sửa toàn diện")
- Ảnh thật mới do Nam chụp theo 8 bước (khay trái = khay KHÍT, khay phải = khay RỘNG): `tests/vision/data/real/live/s01_trong … s08_xoay180_[1-5].png` (trống; 1 vật; 4 vật khay trái; thêm quả cầu khay phải; tay che; lấy cầu ra; dời+xoay ~60°; xoay 180°).
- Module mới `vision/traystate.py`: mỗi khay có ảnh tham chiếu RỖNG đã duỗi thẳng (lề 40 px), so từng ô với chính ô đó (sai khác sáng + độ dốc, ngưỡng theo nhiễu, căn chỉnh ECC xoay+dời, gán mảng thay đổi theo ô gần nhất, giữ trạng thái khi bị che/tay máy). Trạng thái ô: empty / occupied / occupied_unknown / unknown.
- Khay chỉ được học vào nền khi đã XÁC NHẬN rỗng: nút "Khay đang rỗng (xác nhận)" (`/api/tray/empty`), hoặc nhận lại khay đã xác nhận trước đó (so ảnh). Chưa xác nhận → ô "unknown", không học nền. Đã bỏ đường "tự lấy ảnh khay từ nền" (nền cũ có thể có vật).
- Khay dời/xoay: ô đang có vật được vẽ lại bằng ảnh rỗng (`ts.composite`), không chép ảnh hiện tại; dời xa (>15 px hoặc >8°) thì ô đang trống lấy lại ảnh rỗng theo ánh sáng mới; chạm nhẹ thì chỉ căn chỉnh.
- `detect_trays`: bỏ vùng mã ArUco, khớp hình chữ nhật bằng mép trong (bỏ phần vật nhô ra). Tâm khay theo `tray_pose`. Xoay 180°: chọn chiều theo ảnh tham chiếu. Tay che: giữ khay và trạng thái ô khi khay còn lộ ≥ 25%.
- Ô có vật mà không tách được vật → sinh vật "theo ô" (`slot_obj`), tên hình chỉ nhận khi trùng hình ô hoặc độ khớp ≥ 0,93. Khay đang dời thì tạm bỏ vật theo ô và track của chúng (số thứ tự đổi sau khi dời).
- Test: `tray_live_test.py` (8 bước ảnh thật, đạt), `tray_state_test.py` (giả lập 12 ca, đạt), `traylearn_test.py` thêm bước xác nhận + ca "chưa xác nhận không học nền". Repro: synth 13/13, real 14/16 (2 ca R2 = khay đặt đã có vật, chưa từng rỗng → theo spec mới là unknown).
- Web `comp #2` lỗi sẵn (không liên quan vision). App chậm (~3–5 khung/giây) do mảnh ma gần chân đế (nền lưu 05:03 cũ) bị đoán hình mỗi khung — học lại nền trên thảm trống sẽ hết.
- Chi tiết: `docs/bao_cao_vat_trong_khay.md` mục "Kết quả sửa".
- Ghim khay (2026-12-20 tối, Nam: "nhận diện được 10 s thì bám vị trí luôn, lưu luôn"; "hiện tại là khay"; vật ngoài thực tế không xê dịch, chỉ tay máy đưa vật vào khay): khay đã xác nhận rỗng, đứng yên 10 s thì ghim tư thế (ô đứng yên tuyệt đối). Rung/nhiễu ±2,5 px bỏ qua; lệch trung bình > 2,5 px liên tục 1 s (bị chạm) thì giữ trạng thái ô rồi ghim lại chỗ mới; lệch xa (> 15 px / 8°) quá 2 s thì bỏ ghim. Lưu `vision/data/tray_pins.npz` (tư thế + ảnh khay rỗng + vị trí 4 mã); mở lại app thì nạp lại, không cần xác nhận lại; camera lệch 2–200 px thì dời theo mã, lệch hơn thì bỏ. Trang có "📌 đã ghim", ảnh ghi "(ghim)". Vật CHƯA ghim (Nam: hiện tại chỉ khay). Test mới `tray_pin_test.py`.
- Sửa thêm khi chạy thật: bấm xác nhận thì tìm ô lại ngay trên khung lúc bấm (lúc khay vừa đặt, ô tìm sai; app khựng ~2 s mỗi khay); `rect_fit` lỗi khi một cạnh khay bị che (IndexError, 100 lần trong log) → đã chặn, test thêm; căn chỉnh ECC chạy mọi khung (bỏ dùng lại 1 s vì khay ghim mà ảnh rung thì báo nhầm). 25 test vision đạt.
- Sửa tiếp khi Nam thử thật (2026-12-20 khoảng 19h): (1) ECC chỉ nhìn mặt khay trơn nên "không hội tụ" → giờ nhìn cả dải ảnh trừ ô đang có vật, hỏng thì dùng phase correlation; (2) đường viền mảnh do lệch ảnh bị gán cho ô → bỏ mảng thay đổi dày dưới 6 px; (3) ảnh rỗng khay phải bị code cũ ghi đè lệch 60 px → trước khi ghi đè và khi mở lại app, tự tìm ô trên chính ảnh rỗng, phải khớp ≥ 3 ô với vị trí đã lưu (`TrayWatch.ref_ok`), không khớp thì bỏ / không ghi; chặn thêm theo độ khớp độ dốc (`ts.quality` ≥ 0,85); (4) nút xác nhận chỉ áp dụng cho khay CHƯA xác nhận (tất cả đã xác nhận thì xác nhận lại tất cả); (5) ghi file ghim thì giữ bản trước `tray_pins.bak.npz`. Khởi động lại app lúc 19:19 thì cả 2 khay bị bỏ (ảnh rỗng khay trái có lẽ cũng đã bị code cũ ghi đè hỏng) → Nam cần xác nhận lại lúc khay rỗng. 25 test vision đạt.
- Sửa thêm khi chạy thật: khay chưa tìm ra ô nào thì không lấy ảnh tham chiếu (trước đó app báo lỗi "need at least one array to stack"). Chạy lại toàn bộ test vision (24 test) đều đạt. App đang chạy lại với code mới, khoảng 2–4 khung/giây.

## Kiểm tra lỗi vật trong khay (2026-12-20 chiều, Nam: "chỉ kiểm tra và viết test, chưa sửa code production")
- Ảnh thật mới cho test (thêm, không đè): `tests/vision/data/real/2026-12-20_raw7…raw15.png` (raw7, raw8 khay rỗng; raw9/12/13/14/15 có vật trắng trong khay), `2026-12-20_nen_trong.png` (nền thảm trống đã lưu lúc 05:03).
- Test tái hiện (để riêng `tests/vision/repro/`, KHÔNG nằm trong run_all vì đang cố ý báo lỗi): `tray_synth_repro.py` (khay thật `tray_strip.png` + vật trắng cùng màu, chạy đúng chuỗi Background → TrayWatch → TrayLearner → not_tray → classify → in_trays → occupancy), `tray_real_repro.py` (ảnh thật).
- Kết quả: synth 3/13 đạt (10 ca tái hiện lỗi), real 13/16 đạt (3 ca tái hiện lỗi).
- Nguyên nhân đã xác nhận:
  (1) Vật trắng cùng màu khay: điểm tách nền p90 chỉ khoảng 1,0, dưới 10–24% diện tích vượt ngưỡng 1 → bị loại vì CORE_LEVEL 1,3 / min_area (`seg.py:171,174`, ngưỡng Lab 10 ở `bg.py:78`). Vật xám 120 thì nhận đúng.
  (2) `TrayLearner` học cả khay lẫn vật khi khay ở tư thế mới (dịch/xoay hoặc đặt khay đã có vật): `slots.py:418-421, 479-493`.
  (3) `TrayLearner` lấy tâm khay bằng trung bình các đỉnh bao lồi (`slots.py:473`), tâm nhảy hơn 20 px giữa các khung → đồng hồ 3 s bị đặt lại, khay đứng yên mất tới 5,9 s mới được học.
  (4) `detect_trays` (ngưỡng > 165) gộp vật nhô ra hoặc mã ArUco vào khay (raw12: 677×229, raw15: 800×252) → tư thế khay sai, ô sai.
  (5) `TrayWatch` xoay 180° trong < 2 s thì tên ô bị lật (`slots.py:327,338`).
  (6) Khi chưa học khay vào nền, khay + vật thành một mảng to, bị `not_tray` bỏ (`slots.py:366-378`).
- Thử nghiệm: so từng ô với mẫu ô rỗng chung (độ dốc, NCC) KHÔNG tách được (ô có vật 0,67–1,04, ô rỗng 0,41–0,93) → `slot_state` nên so với ảnh khay rỗng ở CÙNG tư thế.
- Chờ Nam duyệt cách làm `slot_state()` rồi mới sửa code.

## Thử lại 4 mã ArUco (2026-12-20, Nam: "mở vision để test xem có nhận được 4 cái mã không, và cả vật nữa")
- Tờ mã của Nam: DICT_4X4_50, cạnh mã đen 30 mm, viền trắng 5 mm. ID 0 trên trái (−185; +185), ID 3 trên phải (+20; +185), ID 1 dưới trái (−185; −185), ID 2 dưới phải (+20; −185), mm tính từ trục xoay đế (theo bản vẽ Fusion của Nam, vùng làm việc phía x âm).
- `vision/markers.py`: dò ArUco 4X4_50 trên ảnh thu về rộng 1280, vẽ viền tím + "MA n" lên khung ảnh, `/api/state` có `markers`. Chưa dùng để đổi pixel ra mm.
- Xem khung ảnh thật (2026-12-20, camera 0 = camera USB nhìn từ trên xuống, 1920×1080, 15 fps): nền là thảm đen (không phải giấy trắng), tay máy nằm giữa khung, không có vật. App chỉ thấy mã ID 3. Nguyên nhân: ảnh dư sáng, ô trắng bị cháy (255) và loang sang ô đen, ô đen chỉ còn xám (khoảng 100–200), nên mỗi mã đọc sai 1–2 bit và bị loại. Thử trên ảnh đó: làm tối ảnh (gamma 2,5–3) và cho sửa nhiều bit hơn (`errorCorrectionRate` 1.0) thì thấy đủ 4 mã, đúng ID và đúng chỗ; nhưng có cấu hình bắt nhầm ID 17, 32, nên phải chỉ nhận ID 0–3. Chưa sửa code, chờ Nam duyệt. Nên giảm phơi sáng camera hoặc giảm đèn trước.
- Thử thật (2026-12-20): camera USB là camera 0 (bị đen khi app Camera của Mac đang mở). Cài đặt bị đổi sang "Vật tối trên nền sáng", 50 px → đặt lại trừ nền, 4400 px; học lại nền khi khung trống. Mã 0 và 2 không nhận vì ô trắng bị loá lan sang ô đen → chỉ đọc giữa ô (`perspectiveRemoveIgnoredMarginPerCell` 0,3, 8 px/ô, `errorCorrectionRate` 0,8), chỉ nhận ID 0–3: 8/10 khung thấy đủ 4 mã, 2/10 thấy 3.
- Mã 1 nhấp nháy (thấy 80% khung) → khung nào thiếu mã thì đọc thêm ở ảnh gốc 1920 và ảnh chỉnh gamma 2; giữ vị trí mã đã thấy thêm 30 khung (vẽ màu nhạt, `held` trong `/api/state`). Đo lại: mã 1 đọc thật 30/30 lần, đủ 4 mã, khoảng 14 khung/giây.
- 2026-12-20: Nam dời thử mã 0, 1 sau khi học nền: mã vẫn nhận đủ 4 ở chỗ mới; phần tách vật thì sinh vật ma (mã nằm trong nền). Đã làm (Nam dời thử mã 1 lần nữa): bỏ vật có tâm nằm trong vùng mã phóng 1,6 lần, cả vị trí mã hiện tại lẫn vị trí lúc học nền (`markers.drop`, `Engine.bg_marks`); áp dụng cả chế độ vật tối. Vị trí 4 mã hôm nay CHỈ LÀ THỬ, chưa phải chỗ đúng; ảnh và pixel lưu ở `vision/data/thu_ma_2026-12-20/` (không dùng làm mốc). Khi đặt đúng: mã cố định so với trục đế theo toạ độ trên tờ mã, camera chỉ cần thấy đủ 4 mã, mỗi lần mở app học lại nền.
- Giảm sáng camera (2026-12-20): đèn ở lớp của Nam chỉ 1 nấc. Camera USB qua OpenCV/AVFoundation trên Mac KHÔNG nhận lệnh phơi sáng / độ sáng / gain (set trả False, ảnh không đổi); khoảng 8% điểm ảnh cháy trắng. Lọc phần mềm không cứu được chỗ cháy. Cách còn lại: miếng phim tối trước ống kính; hoặc tự viết công cụ UVC bằng IOKit (chưa làm); hoặc chạy trên Windows (DirectShow có chỉnh phơi sáng).
- Nhiều khay, vật trong/ngoài khay, giữ vật khi bị che (2026-12-20, Nam: "có thể gắp vật từ khay này sang khay khác, vật không ở khay một màu, ở khay một màu; vật đã nhận liên tục 3 s mà tay người/tay máy đi vào thì vẫn nhận, chỉ khi tay đi qua mà không thấy vật nữa mới xoá"): `slots.detect_trays` dò khay trên ảnh hiện tại (vùng trắng > 165 ở ảnh 1/2, dài ≥ 2,5 lần rộng, trong vùng 4 mã), `TrayWatch` nhớ từng khay (ghép theo tâm), mỗi khay tự tìm ô ngầm; `not_tray` bỏ mảng tách nền chính là khay; `in_trays` gắn `in_tray` (số khay) và `slot` (ô gần trong 0,9 bán kính ô). Vật trong khay viền cam + "[khay]", bảng trên trang ghi "[khay N: ô …]"; `/api/state` có `trays_found`. (Cũ: khay phải có mặt lúc học nền. Nay không cần: học nền khi thảm trống trơn, khay tự được học sau 3 s đứng yên — xem mục "Tự học khay vào nền".) Bán kính ô giới hạn 0,25–0,45 × bề rộng khay (ô tròn lớn chỉ thấy đoạn cung ngắn thì khớp ra quá to/quá nhỏ; nay tâm ô cầu lệch khoảng 10–15 px ở ảnh xấu nhất). Đã trả "Bỏ bóng đổ" về 0,7 (lúc thử mình để 0,35 rồi quên). Khay đứng yên thì cứ 8 s tìm ô lại (ảnh lúc khay mới xuất hiện có thể nhoè/có tay), giữ kết quả nhiều ô hơn; khay đổi cỡ/xoay nhiều thì lấy kết quả mới. "Vật sáng hơn nền" chỉ bỏ chỗ tối đi ở nơi nền tối (L < 45), không xoá vật xám trên khay trắng. Vật khoá không ghép được mà chỗ đó đang bị che (mảng tách nền hoặc màu tím tay máy chiếm > 30% quanh tâm) thì giữ mãi; hết che mà không thấy vật quá 1 s thì xoá. Test mới `trays_test.py` (2 khay đủ 5 ô, vật trong ô trụ tròn gán đúng, vật ngoài khay đúng), lock_test thêm ca 7. 20 test vision đạt.
- Tự học khay vào nền (2026-12-20, Nam: "khay 1 đang có 1 vật trụ tròn kìa" — app báo trống vì khay đặt sau khi học nền, khay + vật dính một mảng): `slots.TrayLearner`. Khay dò được trên ảnh mà vùng khay (nở 8 px) lệch nền > 20 và đứng yên (lệch giữa 2 khung < 4) liên tục 3 s → `Background.absorb` chép vùng đó vào nền. Khay ma: cứ 2 s dò khay trên chính ảnh nền; khay nào không còn trong ảnh hiện tại (tâm cách > 40 px) mà vùng đó lệch nền và đứng yên 3 s → chép ảnh hiện tại vào nền. Học xong thì lưu lại cache nền. Quy trình Nam chốt (2026-12-20): "Nhận diện lại nền" làm khi thảm trống trơn (chỉ 4 mã + tay máy); sau đó đặt khay RỖNG, chờ 3 s rồi mới thả vật (vật có sẵn lúc học khay thành nền). Vật rất trắng nằm thụt sâu trong ô trắng có thể khó tách — cần thử vật thật. Test mới `traylearn_test.py` (học khay 1 lần, vật xám nhạt thả vào ô trụ tròn được tách và khay báo 1 vật, nhấc khay thì xoá khay ma). 22 test vision đạt.
- Sửa: vật thả vào khay bị học thành nền (2026-12-20, ảnh của Nam: 2 vật trong khay 2 mà báo trống): `TrayLearner` nhớ tư thế khay đã học (`learned`: tâm < 12 px, góc < 2,5°, dài < 6%); khay vẫn ở tư thế đó thì không học nữa (thay đổi trên khay là vật); vùng "ma sáng" có tâm nằm trong khay hiện tại thì bỏ qua. Học lại nền thì quên danh sách. traylearn_test: vật nằm yên 4,5 s trong ô vẫn được nhận. 22 test vision đạt.
- Vật ma quanh khay + chậm (2026-12-20, Nam: "vẫn có 18 ?"): khay cũ trong nền dính liền khay mới nên không dò được thành khay. `TrayLearner` giờ chạy trên ảnh nhỏ (1/3), xét tỉ lệ điểm đổi > 40 mức xám (≥ 12%) thay vì trung bình; thêm ứng viên "ma sáng": nền sáng (> 150) mà ảnh hiện tại tối (< 100), trừ vùng tím tay máy, mảng ≥ 0,15% ảnh, đứng yên 3 s thì làm mới. Ảnh thật: 3 vật ma quanh khay mất sau 3 s. Đoán tên hình mất ~680 ms khi có 6 mảng ma lớn (nguyên nhân chậm). Khay đã đủ 5 ô thấy rõ thì không tìm ô lại; còn ô đoán thì 20 s thử lại (tìm ô ~5 s CPU, tranh GIL với luồng chính). Sau sửa: ~6–8 khung/giây với 2 khay. 22 test vision đạt.
- Sửa tiếp khay (2026-12-20, ảnh của Nam: khay 2 có vật trắng dính vào thì ô suy ra bị phóng to; còn vật ma "130 ?", "119 trụ tròn (khoá)" ở chỗ cũ của khay sau khi xoay/dời khay): `by_layout` khớp lại chiều dài và độ dời khay từ các ô thấy rõ (bình phương tối thiểu, chiều dài trong 0,7–1,3 lần viền), bán kính ô theo tỉ lệ chiều dài (0,065/0,094/0,078/0,098/0,089 L); `TrayLearner` xét cả khay trong ảnh nền (trừ khay trùng khay hiện tại: tâm < 10 px, góc < 3°), khi học một vùng thì gộp mọi vùng khay chồng lên nó (xoá luôn chỗ cũ). `BaseFollow.ensure`: mở cổng mà ESP32 chưa trả lời (đang khởi động lại) thì chờ 2 s thử lại. traylearn_test thêm ca xoay khay 25° tại chỗ (không còn vật ma). 22 test vision đạt.
- Mẫu khay chung (2026-12-20, Nam: "2 khay như nhau, chỉ khác độ rộng ô" — khay khít và khay rộng): `slots.LAYOUT` thứ tự ô dọc khay trụ tròn (−0,411 L), trụ vuông (−0,237), lục giác (−0,056), tam giác (+0,137), cầu (+0,38), bán kính 0,265/0,385/0,32/0,40/0,37 × bề rộng. `by_layout` thử cả 2 chiều khay, ghép từng ô dò được vào vị trí mẫu gần nhất (sai < 0,07 L), chọn chiều ghép được nhiều ô và đúng hình nhất; tên ô theo vị trí; khuôn đúng hình mà khớp kém (> 2 lần) hoặc lệch tâm > 0,35 r thì lấy tâm khuôn tốt nhất; ô không thấy (bị đèn chiếu mất vành) thì đặt theo mẫu (`guess`). Ít hơn 2 ô ghép được thì quay về cách gán cũ. Ảnh thật 2 khay (một khay đặt ngược chiều): cả 2 đủ 5 ô đúng chỗ, ô cầu khay 1 suy từ mẫu. 22 test vision đạt.
- Mỗi hình một vật, một ô (2026-12-20, Nam: "mỗi hình dạng chỉ có 1 cái, tối ưu lại khay"; "nhận diện khay nào trống, khay nào không"): `slots.assign` xếp tên cho mọi ô cùng lúc (duyệt hết cách gán, mỗi hình tối đa một ô, chi phí = log(sai số hình đó / sai số tốt nhất của ô), bỏ ô tốn log 3, ô cầu phải "rộng chỗ" hơn ô trụ tròn). `occupancy`: mỗi khay có `count`, `occupied` (ô có vật; vật chưa rõ tên chỉ tính khi nằm trong một ô và cỡ ≤ 2,6 × bán kính ô, để mảng ma to không bị đếm); ảnh ghi "khay N: trong / k vat", ô có vật tô cam; trang ghi "Khay N: trống / k vật (ô …) · ô trống: …". slots_test thêm ca xếp mỗi hình một ô, trays_test thêm khay có vật/khay trống. 21 test vision đạt.
- Tự tìm ô khay (2026-12-20, Nam: "ở khay thì tìm tâm của các ô để còn xác định được vật mà thả vào"): `vision/slots.py`. Làm gọn viền khay theo vùng trắng (`tight_hull`), duỗi thẳng khay (affine theo `tray_pose`), Canny (10/30) trong lòng khay, gom các đoạn cạnh gần nhau dọc khay (< 0,3 × bề rộng) thành một ô, rồi khớp khuôn (tròn/vuông/lục giác/tam giác) vào các đoạn cạnh nhìn thấy (khoảng cách tới viền khuôn, lấy 80% điểm gần nhất, dò tâm/cỡ/góc từng bước 8→0,5 px): chỉ cần 3 phía có cạnh là đủ (phía được chiếu sáng thường không thấy cạnh). Chọn hình: ô "chắc chắn" (hình tốt thứ nhì sai ≥ 1,35 lần hình tốt nhất) giữ hình của nó, mỗi hình đa giác chỉ một ô; ô "không chắc" (vd ô tròn lớn chỉ thấy một đoạn vành, mọi hình khớp gần bằng) loại các hình đa giác đã có chủ, ưu tiên tròn nếu sai ≤ 1,6 lần; khi có ≥ 2 ô tròn, ô nào cách ô kế bên xa hơn (khoảng cách tâm trừ bán kính ô kế bên) là ô to, tức ô quả cầu (bán kính khớp từ một đoạn cung ngắn không tin được; đã thử lọc "điểm xa tâm nhất" và tăng tương phản cục bộ, đều không giúp). Kết quả lưu theo toạ độ dọc/ngang khay, tính ngầm (khoảng 2 s), khay dời/xoay thì ô đi theo; tính lại khi khay đổi cỡ (> 15%/25%) hoặc xoay so với lúc tính > 20°. Ảnh ghi "khay (tu tim o)", vẽ viền từng ô. Ảnh thật (3 vị trí khay, camera xoay): đủ 5 ô đúng tên (tròn nhỏ, vuông, lục giác, tam giác, tròn lớn). Test mới `slots_test.py` (ảnh khay thật `tests/vision/data/tray_strip.png`, xoay 0/35/−120°: đủ 5 ô, tâm lệch < 1,3 px, ô tròn lớn < 6 px). 19 test vision đạt.
- Bỏ qua tay máy (2026-12-20, ảnh của Nam: tay máy xoay đế thành vật ma "35 ?"/"41 ?", có đặt khay vào, app nhận ra khay): thân tay máy tím (HSV đo được H 125–129, S 72–116; vật trắng S < 45, da tay H ~10). Tuỳ chọn `ignore_arm` (ô "Bỏ qua tay máy (màu tím)"): điểm tím (H 112–148, S ≥ 45, V ≥ 50) ở ảnh hiện tại HOẶC ở ảnh nền (nở 5×5 ở ảnh nhỏ) thì xoá điểm số, nên cả chỗ tay đang ở lẫn chỗ tay vừa rời không thành vật. Bật trong config của Nam. Test mới `arm_ignore_test.py` (tay xoay: 3 vật → 1 vật thật). 18 test vision đạt.
- Lưu nền (2026-12-20): học nền xong thì lưu `vision/data/bg_cache.npz` (ảnh nền uint8, sigma float16, góc 4 mã); mở camera thì nạp lại nếu cùng camera, cỡ ảnh, phơi sáng, khử nhiễu, khỏi học lại; camera lệch chút thì phần chỉnh theo 4 mã tự khớp. Bấm "Nhận diện lại nền" thì học và lưu đè. Cờ "camera bị xê dịch": khi đã có vùng 4 mã thì bỏ phép đo vân (thảm đen ít vân nên báo nhầm, match ~0,39), chỉ dựa vào tỉ lệ điểm thay đổi. Test mới `bgcache_test.py`. 17 test vision đạt.
- Tự chỉnh nền khi camera bị dời (2026-12-20, ảnh của Nam: camera bị chạm, mảng ma "65 ?" rất to): nhớ góc 4 mã lúc học nền (`bg_marks` theo ID); mỗi khung so với góc mã hiện tại, trung vị độ dời 2–200 px và homography RANSAC (3 px) khớp ≥ 12 góc (≥ 3 mã cùng dời) thì `Background.warp(H)` uốn nền (acc, sigma) theo, dời luôn `bg_marks`. Chỉ 1 mã bị dời bằng tay thì không chỉnh. `/api/state` bg.aligned đếm số lần chỉnh. Chỉnh đúng cho mặt bàn; vật cao (tay máy) dời nhiều thì có thể lệch chút, khi đó học lại nền. Test mới `align_test.py` (camera dời 25/−18 px, xoay 1,5°: 9 vật ma → 1 vật thật). 16 test vision đạt.
- Vật khoá dính tay (2026-12-20, ảnh của Nam: "11 lục giác (khoa)" ôm cả bàn tay): track khoá nhớ `ref` = kết quả gần nhất khi cỡ còn bình thường; mảng ghép to hơn 1,6 lần (`merged`) thì `pin_merged` tìm trong mảng các mảng sáng (ngưỡng max(Otsu, p99 − 40)) có diện tích 0,5–1,8 lần mặt trên cũ, lấy cái gần chỗ cũ nhất; viền, tâm, hộp dời theo; không thấy thì giữ chỗ cũ (`held`). Track khoá đo khoảng cách từ vị trí đã ghim của khung trước (`Track.last`), nên tay rút ra thì vật khoá bám đúng vật. Test mới `pin_test.py` (dính tay vẫn theo đúng lục giác, che kín thì giữ chỗ cũ). 15 test vision đạt.
- Lớp phân vùng (2026-12-20, Nam: "thêm lớp semantic nữa"): nút hiển thị thứ 3 "Phân vùng" (`view=seg`, `draw.semantic`): nền tối đi, mỗi vật tô màu theo loại (trụ tròn xanh dương, trụ vuông cam, lục giác xanh lá, tam giác tím, cầu vàng, chưa rõ đỏ), mặt trên tô đậm hơn, bảng chú thích góc phải. Một lần chạy test vision báo 1 lỗi, chạy lại 3 lần đều đạt, chưa rõ test nào chập chờn.
- Sửa khoá (2026-12-20, ảnh của Nam: tay cầm trụ tròn đã khoá thì ra "8 ?"): tay vào trước thành track riêng, mảng dính tay+vật bị ghép cho track của tay. Giờ track đã khoá được ghép trước mọi track khác; giữa các mảng, mảng có đúng hình đã khoá được ưu tiên (khoảng cách × 0,3, `LOCK_SAME`), nên tay rút ra thì vật khoá bám theo trụ tròn. lock_test thêm ca 6. 14 test vision đạt.
- Khoá vật (2026-12-20, Nam: "nhận diện được trụ tròn liên tục trên 3 s thì tự khoá, dùng tay đẩy đi vẫn nhận, chỉ khi vật không ở đó mới thôi"): `track.py` — tên đa số giữ nguyên và track được ghép mọi khung trong ≥ 3 s (`LOCK_S`) thì khoá tên; track đã khoá: cổng ghép max(80 px, 1,5 × cỡ), không xét cỡ (dính tay), tên giữ nguyên, mất tối đa 1 s (`LOCK_MISS_S`) vẫn giữ (cờ `held`), quá 1 s thì bỏ. Ảnh ghi "(khoa)", bảng trên trang có 🔒, cột tâm dùng tâm mặt trên. Test mới `lock_test.py` (khoá sau 3,5 s; đẩy 60 px/khung, cỡ gấp đôi, tên nhiễu vẫn giữ số và tên; che 0,5 s giữ; lấy đi 1,2 s thì bỏ; vật chưa khoá nhảy xa thành vật mới). 14 test vision đạt.
- Sửa tiếp (2026-12-20, ảnh của Nam: trụ tròn nằm vắt mép vùng ra "?", tam giác nhìn xiên ra "?"): vùng xoá điểm số nới thêm 80 px (theo ảnh 1920) rồi mới lọc theo tâm, vật vắt mép không bị cắt; `face_rescue`: vật chưa có tên thì khớp mẫu trên mặt trên (`fit_face`, ngưỡng 0,85), mặt tròn → trụ tròn. Ảnh thật: tam giác theo cả khối 0,89 ("?") → theo mặt trên 0,96 "tam giác". face_test thêm tam giác nhìn xiên; 13 test vision đạt.
- Chỉ xét trong 4 mã (2026-12-20, Nam: "tập trung vào các điểm trong 4 mã, ngoài thì không cần quét"): `Markers.region()` = bao lồi 4 mã (vị trí thấy gần nhất), `bg.detect(roi=)` xoá điểm số ngoài vùng trước khi tách, `inside()` lọc thêm cho mọi chế độ; vẽ viền cam; chưa từng thấy đủ 4 mã thì quét cả khung. Mặt trên trụ tròn: lấy hình tròn lớn nhất nằm trong vùng sáng (biến đổi khoảng cách); ngưỡng mặt trên = max(Otsu, phân vị 95 − 35), mở hình theo cỡ vật để cắt đuôi. Thêm `/raw.png` (ảnh gốc). Test mới `region_test.py`; face_test thêm trụ tròn có mặt bên hứng đèn. 13 test vision đạt.
- Khoanh mặt trên (2026-12-20, Nam: "nhận diện mỗi mặt của nó thôi, không cần cả thân"): `shapes.top_hull` tách phần sáng (Otsu) trong vùng vật, lấy mảng lớn nhất 25–85% diện tích, chênh sáng ≥ 25, không thì giữ cả viền; quả cầu giữ cả khối. `add_faces` thêm `face`, `fx`, `fy` (tâm mặt trên) sau khi theo dõi; viền xanh và chấm đỏ vẽ theo mặt trên; `/api/state` có `fx`, `fy`. Tên hình vẫn tính trên cả khối. Thêm tuỳ chọn "Vật sáng hơn nền" (`bright_only`, `Background.bright`): bỏ mọi chỗ tối đi so với nền (bóng đổ trên thảm đen; ngưỡng bóng cũ không bắt được vì thảm quá tối). Bật trong config của Nam. Test mới `face_test.py` (viền khớp mặt trên ±15%, tâm lệch < 4 px), `bright_test.py`; 12 test vision đạt. Ảnh thật: viền ôm đúng mặt trên lục giác.
- Vật không được nhận (2026-12-20): "Diện tích nhỏ nhất" 4400 (quy về ảnh rộng 1280, tức khoảng 9900 px ở 1920) lớn hơn khối lục giác khi camera cao 64 cm → bị lọc. Hạ 800 thì nhận "lục giác"; đặt 1500 cho config của Nam.
- Khử nhiễu (2026-12-20, Nam hỏi): `vision/denoise.py` trung bình theo thời gian, điểm ảnh đổi > 25 (vật/tay di chuyển) lấy ngay khung mới. Mức 1/2/3 (hệ số 0,5/0,3/0,15): nhiễu 6 → 3,5 / 2,6 / 1,8; vật mới hiện ngay khung đầu; 2–6 ms/khung. Cấu hình `denoise`, ô "Khử nhiễu" trong thẻ Camera; Nam đang để mức 2 (Vừa), đã học lại nền. Test mới `denoise_test.py`; 10 test vision đạt.
- Độ cao camera (Nam đo 2026-12-20): ống kính cách mặt bàn khoảng 64 cm (Nam sửa từ 67). Dùng khi đổi pixel ra mm: đỉnh vật cao h nằm cách điểm ngay dưới camera một đoạn r thì trên ảnh bị lệch ra ngoài khoảng r·h/(640 − h) mm (vd vật cao 40 mm, cách 200 mm → lệch khoảng 13 mm), nên phải bù theo chiều cao vật trước khi gửi lệnh `go`.
- Chỉnh camera bằng code (2026-12-20, Nam: "tác động bằng code chứ không vật lý"): tự viết `vision/tools/uvc_ctl.c` (C, IOKit, build bằng clang có sẵn: `clang -O2 -o vision/tools/uvc_ctl vision/tools/uvc_ctl.c -framework IOKit -framework CoreFoundation`), gửi lệnh UVC thẳng xuống camera 4c4a:4a55. Chạy không tham số: liệt kê ae_mode, exposure (80–100000, đơn vị thực tế ~µs), brightness −127..127, contrast, saturation, gamma, backlight, gain 1–7. `uvc_ctl ae_mode 1 exposure 10000` = tay 10 ms; `ae_mode 8` = tự động. Đo: tự động sáng TB 113, cháy 5,4%; tay 10 ms sáng TB 79, cháy 1,5–2%, vẫn đủ 4 mã; gain gần như không tác dụng. Chọn 10 ms (bội số 10 ms, không sọc dưới đèn 50 Hz). App: cấu hình `exposure` (0 = tự động, 5000/10000/20000/30000), áp dụng mỗi lần mở camera và khi đổi trên trang (ô "Phơi sáng" trong thẻ Camera), đổi thì tự học lại nền; `/api/state` có `exposure`, `exp_err`. config.json của Nam đặt 10000. Test vision đạt.

## Khung làm việc thay cho 4 mã ArUco (Nam quyết 2026-12-12, chờ chốt chi tiết)
- Nam: không cần 4 mã ArUco; chỉ cần một khung làm việc để Nam biết đặt vật vào trong khung đó.
- Mình hiểu (chờ Nam xác nhận):
  - Nam đặt khung một lần bằng cách bấm 4 góc trên khung ảnh (ví dụ 4 góc tờ giấy trắng, hoặc khung kẻ trên giấy);
  - khung vẽ trên hình camera để Nam biết chỗ đặt vật;
  - chương trình chỉ tìm vật và khay bên trong khung; tay, người, bàn bên ngoài bị bỏ qua; vật đè lên cạnh khung thì bỏ;
  - lưu trong `vision/config.json`; dời camera thì đặt lại.
- Hệ quả: mã ArUco còn dùng để đổi pixel ra mm cho tay máy. Bỏ mã thì đề xuất hiệu chỉnh một lần khi tay đã lắp: đặt vật ở 4 chỗ trong khung, lái kẹp tới từng vật, bấm lưu. Cách này không cần thước và tự bù chỗ camera nhìn xiên với vật cao 50 mm. Chờ Nam duyệt.

## Bố trí theo trang của Nam
Nguồn: trang "Bố trí tay máy và camera 3D", https://claude.ai/artifact/DEcf6cLs8z9q4iFAz3hWqR

Ngày 2026-12-12 Nam nói trang "chắc là còn đúng", riêng độ cao thì chưa chốt.

- Việc của tay: phân loại vật theo hình, thả mỗi vật vào đúng hõm của một khay có 5 hõm theo hình.
- 5 vật: trụ tròn, trụ vuông, lục giác, tam giác, khối tròn lớn. Mỗi lượt chỉ đặt 1–2 vật.
- Vùng đặt vật: nền giấy trắng mờ, phía trước bên phải tay máy, cách đế khoảng 95–200 mm. Tầm với của tay khoảng 200 mm.
- Khay 5 hõm: phía trước bên trái, cách đế khoảng 150 mm.
- Camera:
  - cao 55 cm, chúc chéo khoảng 13°;
  - gắn trên khung chữ T, cột đặt sau tâm đế 13 cm;
  - góc rộng khoảng 60°, khung hình 16:9.
- Trang vẽ 4 mã ArUco bao cả khay và vùng đặt vật; Nam đã bỏ mã, thay bằng khung làm việc (2026-12-12). Nền là giấy trắng khổ A2, vùng làm việc khoảng 52 × 31 cm.
- Khi camera chụp, tay dạt sang phía khay để không che vùng đặt vật.

## Yêu cầu vision đã chốt (Nam nói trong cuộc trò chuyện)
- Chương trình Python chạy trên Mac, nằm trong `vision/`.
- Tab Vision trên web phải có khung ảnh vision: hình camera kèm khung vật nhận được (2026-12-12).
- Vật (2026-12-12): 5 vật khác hình dạng, cùng một màu, hầu hết cỡ khoảng 2,5 cm, cao 50 mm. Màu xám (Nam chốt 2026-12-12; vật nhựa xám mờ như lúc thử camera).
- Vision làm hai việc (Nam nói 2026-12-12):
  - nhìn vật, biết nó là hình gì;
  - nhận diện khay và các hõm, để thả vật vào đúng hõm của hình đó.
- Camera:
  - Bây giờ dùng camera FaceTime của Mac.
  - Khi Nam cắm hub sẽ có thêm một camera USB, nên chương trình phải chọn được camera nào dùng và nhớ lựa chọn đó.
- Không hàn, không sửa phần cứng. Không cài thêm công cụ khi Nam chưa cho phép.

## Ảnh khay thật (Nam gửi 2026-12-12)
- Khay nhựa in 3D màu đen, 5 ô xếp một hàng: tròn lớn (lòng chảo, cho quả cầu), tam giác, lục giác, vuông, tròn nhỏ.
- Vật trong ảnh này màu đen, mặt bóng: trụ tròn, trụ vuông, lục giác, tam giác, và khối tròn lớn là quả cầu. Vật thật dùng khi chạy là màu xám (Nam chốt 2026-12-12).
- Có 2 kiểu khay, cùng 5 hình (Nam nói 2026-12-12):
  - kiểu 1: ô gần vừa khít với vật (giá đang cắm vật trong ảnh);
  - kiểu 2: ô to hơn vật (khay có 5 ô trống trong ảnh).
- Chương trình phải dùng được cả hai kiểu và tự biết đang là kiểu nào (theo cỡ khay).
- Kiểu 1 cần chính xác khoảng 1–2 mm và phải xoay vật đúng hướng ô. Với servo rẻ, không có cảm biến, đây là phần khó nhất; làm kiểu 2 trước.
- Vật ban đầu nằm rời bên ngoài khay. Mỗi lần chạy chỉ dùng 1 trong 2 khay. Khay càng khít thì điểm càng cao (Nam nói 2026-12-12).
- Để lấy điểm khay khít, dự kiến: trước khi nhả, camera nhìn lại vật đang treo trên ô, tính độ lệch rồi chỉnh tay vài lần cho khớp. Camera bù cho sai số của servo.
- Cách nhận khay dự kiến: khay đen nằm trên giấy trắng thì tách khối chữ nhật rất dễ. Từ vị trí và hướng của khối đó suy ra vị trí 5 ô theo thứ tự cố định. Đầu nào là ô tròn lớn thì nhìn ô to nhất. Không dựa vào việc thấy rõ lòng ô, vì đen trên đen khó thấy.
- Khay và vị trí khay là cố định (Nam nói 2026-12-12). Không cần đọc hình từng ô:
  - camera chỉ tìm vị trí và hướng của cả khay (khay đen trên giấy trắng);
  - vị trí từng ô suy ra từ sơ đồ ô của khay đó;
  - sơ đồ ô mỗi kiểu khay dạy một lần: Nam bấm vào từng ô trên khung ảnh, chọn tên hình; lưu ngay khi chọn. Không cần đo thước.
- Thứ tự ô khay rộng trong ảnh: tròn lớn, tam giác, lục giác, vuông, tròn nhỏ.
- Vật bóng nên có đốm sáng trắng trên mặt; phần mềm phải lấp các đốm này khi tách vật.
- Quả cầu và trụ tròn nhìn từ trên đều tròn, phân biệt bằng cỡ.

## Gán nhãn bằng chuột (Nam nói 2026-12-12, đã làm)
- Nam dùng chuột gán nhãn các vật cho chương trình. Trang vision, chế độ **Gán nhãn vật**:
  - bấm **Dừng hình**, bấm vào một vật rồi chọn tên hình;
  - viền xanh sai thì bấm **Vẽ viền**, bấm các góc của vật, bấm đúp để xong;
  - mỗi lần gán lưu một mẫu (ảnh, viền, tên, nhãn YOLO) trong `vision/data/`. Bấm **Hoàn tác** để xoá mẫu vừa gán.
- Chế độ **Dạy khay**: chọn kiểu khay, bấm vào giữa từng ô rồi chọn hình của ô.

## Mô hình nhận hình (Nam chốt OpenCV cổ điển, YOLO dự phòng)
- Không dùng mạng nơ-ron. Dùng OpenCV cổ điển:
  - tách vật đen khỏi giấy trắng bằng ngưỡng sáng tối;
  - khớp mẫu hình học: mỗi họ hình (tròn, vuông, lục giác, tam giác) thử mọi góc xoay, kéo dài theo trục chính để bù mặt bên, chọn họ có độ trùng (IoU) cao nhất;
  - quả cầu và trụ tròn phân biệt bằng cỡ.
- Đổi so với đề xuất đầu (so với mẫu gần nhất): camera nhìn xiên nên mặt trên lệch khỏi chân vật 2–3 cm, đường viền bị kéo dài gần gấp đôi và đổi theo chỗ đặt vật. So mẫu thì phải gán rất nhiều mẫu ở mọi chỗ; khớp mẫu hình học tự bù được việc này. Đã thử trên ảnh giả lập: đúng 100%.
- Mẫu Nam gán bằng chuột dùng để: đặt ngưỡng cỡ cầu / trụ tròn, bấm "Kiểm tra mẫu" xem nhận đúng bao nhiêu, và làm dữ liệu YOLO (đã lưu sẵn đúng định dạng).
- Lý do chọn: 5 hình đơn giản, bố trí cố định, đen trên trắng; chạy nhanh trên Mac, không cần GPU, chỉ cần opencv-python và numpy, giải thích được khi bảo vệ.
- Dự phòng: nếu đồ thật nhận không đủ chắc, dùng các mẫu đã gán để huấn luyện YOLO bản nhỏ. Phải cài thêm thư viện lớn (PyTorch, vài trăm MB), Nam cho phép thì mới cài.

## Đề xuất của mình, chờ Nam duyệt
- Ba cách ra lệnh: bấm vào vật trên khung ảnh; bấm tên hình; tự xếp hết các vật.
- Hiệu chỉnh không cần thước: đặt vật ở 3–4 chỗ, lái kẹp tới từng chỗ rồi bấm lưu.
- Bấm Dừng khẩn cấp trên web thì vision dừng theo.
- ESP32 vào WiFi nhà, để Mac không mất internet khi chạy vision.

## Cần đo khi có đồ thật
Số trên trang là ước đoán từ ảnh, chưa đo.

| Thứ cần đo | Trên trang đang vẽ |
|------------|--------------------|
| Chiều cao các vật | đã chốt: 50 mm |
| Khối tròn lớn | rộng 46 mm |
| Độ mở tối đa của kẹp | hai má cách nhau khoảng 50 mm, chưa mô phỏng độ mở thật. Khối tròn lớn 46 mm là sát. |
| Kích thước hõm và vị trí khay | hõm rộng hơn vật vài mm |
| Màu vật | đã chốt: xám. Cần đo độ sáng của vật so với giấy trắng (cần dưới khoảng 0.7 lần) |

## Cách làm dự kiến
- Tách vật khỏi nền giấy trắng. Vật màu gì cũng được, chỉ tránh trắng hoặc màu rất nhạt. Vật thật màu xám: dùng ngưỡng 0.8.
- Không dùng mã ArUco (Nam quyết 2026-12-12). Chỉ xét vật trong khung làm việc; đổi pixel ra mm bằng hiệu chỉnh tay–camera 4 điểm (chờ duyệt). Cách này đúng cả khi camera nghiêng.
- Độ cao camera chưa chốt cũng được:
  - đặt cao bao nhiêu cũng chạy, miễn camera thấy cả khung làm việc;
  - camera góc rộng 60° thì cần cao khoảng 55 cm trở lên mới thấy hết vùng 52 × 31 cm; camera góc rộng hơn thì đặt thấp hơn được;
  - dời hoặc đổi độ cao camera thì đặt lại khung và hiệu chỉnh lại.
- Chiều cao vật: 50 mm (đã chốt). Dùng để kẹp ở độ cao an toàn, nhấc vật qua thành khay, và bù chỗ camera nhìn xiên.
- Khay là của thầy giáo, màu chưa rõ. Nhiệm vụ chỉ là đặt vật vào đúng ô của khay, không cần biết hõm sâu bao nhiêu: tay đưa vật tới ngay trên ô rồi nhả (Nam nói 2026-12-12).
- Khay: camera tìm cả khay, vị trí ô suy ra từ sơ đồ Nam dạy bằng chuột (đã làm, xem bước 2).
- Nhận 5 hình bằng khớp mẫu hình học (đã làm, xem mục Mô hình nhận hình). Hai vật tròn phân biệt bằng cỡ.
- Camera nhìn xiên, nên vật cao thì camera thấy cả mặt bên, đường viền bị kéo dài. Phần mềm sẽ bù theo chiều cao vật, nên cần biết chiều cao thật.
- Thả vào hõm cần chính xác vài mm, và phải xoay cổ tay cho vật khớp hướng của hõm. Miệng hõm vát hoặc loe thì vật dễ tự trượt vào hơn.
- Vùng đặt vật cách đế 95–200 mm. Ở bước 4 cần kiểm tra tay có với tới mép trong không, vì giới hạn khớp hiện tại là tạm.

## Lộ trình vision (đề xuất)
Bước nào chạy thử ổn mới sang bước sau. % là phần của cả bản vision.

1. Camera tách vật khỏi nền giấy trắng, có khung ảnh vision xem trên trình duyệt, chọn được camera (15%). Chưa cần tay máy.
2. Nhận 5 hình (trụ tròn, trụ vuông, lục giác, tam giác, quả cầu), tìm vị trí và hướng của khay, dạy sơ đồ ô cho từng kiểu khay (10%).
3. Khung làm việc (chỉ xét vật trong khung); đổi pixel ra mm bằng hiệu chỉnh tay–camera 4 điểm, bù chiều cao vật (10%). Không dùng mã ArUco (Nam quyết 2026-12-12).
4. Firmware có lệnh tới điểm x, y, z, xoay kẹp theo hướng vật, báo đã nhận / xong / lỗi (20%). Hiện tay chỉ có lệnh nhích tương đối `ik dr dz`.
5. Python điều khiển tay qua WiFi (10%):
   - khung ảnh vision hiện trong tab Vision của web ESP32;
   - bấm vào vật trên khung ảnh thì tay đưa kẹp tới phía trên vật.
6. Gắp 1 vật và thả vào đúng hõm (15%).
7. Tự xếp (10%):
   - mỗi lượt 1–2 vật; xếp xong thì tay dạt sang phía khay cho camera nhìn;
   - bỏ qua vật ngoài tầm, xử lý khi gắp trượt, dừng khẩn thì vision dừng theo.
8. Hoàn thiện tab Vision (10%): nút chạy / dừng, danh sách vật, trạng thái.

Lưu ý: Mac vào WiFi RobotArm thì mất internet, Claude Code cũng mất kết nối. Đề xuất làm chế độ ESP32 vào WiFi nhà trước bước 5.

## V1: còn lại
- Giao thức lệnh JSON có phản hồi (đã nhận / đang chạy / xong / lỗi). Sẽ làm cùng bước 4 vision.
- ESP32 vào WiFi nhà.
- W/S/Q/E đi đường thẳng thật, trượt dọc mép tầm với.
- Đường tốc độ mượt hơn (S-curve).
- Lệnh Serial còn nhận giá trị sai kiểu `nan`.
- Mật khẩu WiFi 12345678 yếu.
- Tư thế mặc định và park thật: chờ Nam đưa số. Số hiện tại trong `config.h` là tạm.

## Chưa thử trên ESP32 thật
Mới build và thử với ESP32 giả:
- nạp OTA (ghi flash, khởi động lại, trang tự kết nối lại);
- số đo sóng WiFi;
- tự dừng phát lại khi mất kết nối;
- Park trên servo thật.

## Kiểm tra
- `./tests/run_all.sh`: chạy hết, khoảng 3 phút.
- `./tests/run_all.sh host`: chỉ test C++, vài giây.
- `./tests/run_all.sh web`: chỉ test trang web.
- `./tests/run_all.sh vision`: chỉ test vision (cần `venv/`), khoảng 20 giây.
- `./tests/run_all.sh tools`: chỉ test công cụ trên Mac (`firmware/tools/jog.py`), vài giây.

Các thư mục:
- `tests/host/`: test C++ chạy trên Mac cho code trong `firmware/src`: PCA9685, hồ sơ tốc độ, IK, bộ bù, chặn mặt bàn, OTA, lệnh `go`.
- `tests/vision/`: tách vật, nhận hình, khay, server vision, giao diện bấm chuột. Ảnh giả lập ở `synth.py`.
- `tests/web/`: mở trang web trong Edge chạy ngầm. Có hai loại:
  - bản mô phỏng (`docs/web_preview.html`);
  - trang thật nói chuyện với ESP32 giả (`mock.py`).

Lần chạy gần nhất: 2026-12-17, 165 giây, đạt cả 28 mục: 7 test C++, 1 test công cụ, 9 test vision (có `arm_test`), 9 lượt trên bản mô phỏng, 2 lượt với ESP32 giả.

## Nhật ký
- 2026-12-09: dựng project, web V1, sơ đồ nối dây qua PCA9685.
- 2026-12-10: chuyển động mềm, bộ bù, OTA, lưu lộ trình kiểu B, trạng thái WiFi, park, chặn mặt bàn theo quãng đường thật.
- 2026-12-12:
  - Bắt đầu vision (chốt yêu cầu). Chuyển bộ test vào `tests/`. Thêm file tiến độ này.
  - Tìm thấy trang "Bố trí tay máy và camera 3D" của Nam. Sửa lộ trình vision theo trang đó.
  - Vision bước 1: tách vật, khung ảnh vision trên web, chọn camera; camera Mac chạy được.
  - Vision bước 2 trên ảnh giả lập: nhận 5 hình, tìm khay, gán nhãn và dạy khay bằng chuột.
