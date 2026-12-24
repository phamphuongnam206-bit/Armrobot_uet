# Robot Arm 5DOF + Gripper (ESP32)

Tay máy 5 khớp + 1 kẹp, điều khiển bằng ESP32-S3-N16R8 (code vẫn build được cho board cũ ESP32 DevKit V1 DOIT).

Servo nối qua module **PCA9685** (I2C, địa chỉ 0x40):

| PCA9685 | ESP32-S3 | ESP32 DevKit V1 (cũ) |
|---------|----------|----------------------|
| VCC     | 3V3      | 3V3                  |
| GND     | GND      | GND                  |
| SDA     | GPIO8    | GPIO21               |
| SCL     | GPIO9    | GPIO22               |

Sơ đồ: `docs/so_do_noi_day_6servo.json` (EasyEDA, vẽ theo board cũ).

| Servo | Khớp           | Loại   | PCA9685 |
|-------|----------------|--------|---------|
| M1    | xoay đế        | MG996R | CH0     |
| M2    | vai            | MG996R | CH1     |
| M3    | khuỷu          | MG996R | CH2     |
| M4    | gập cổ tay     | MG90S  | CH3     |
| M5    | xoay cổ tay    | MG90S  | CH4     |
| M6    | kẹp            | MG90S  | CH5     |

- PCA9685: VCC = 3.3V (từ ESP32), V+ IN = 5V nguồn tổ ong, OE nối GND, **GND chung**.
- Không cấp 5V vào VCC của PCA9685. Không nối 3V3 vào V+ (chân sát VCC).
- ESP32 lấy điện từ cáp USB (S3: cổng ghi COM); chân 5V/VIN để trống. Bật nguồn tổ ong trước, cắm USB sau.

## Cấu trúc
- `firmware/` – PlatformIO (Arduino). Cấu hình servo ở `src/config.h`.
- `vision/` – Python chạy trên Mac: camera tìm vật ngoài khay và chọn ô để thả (xem mục **Vision**).
- `docs/` – tài liệu. Tiến độ và việc còn lại: `docs/tien_do.md`.
- `tests/` – kiểm tra tự động: `./tests/run_all.sh` (thêm `host`, `tools`, `vision` hoặc `web` để chỉ chạy một phần).

## Vision
Chạy trên Mac bằng Python trong `venv/` (đã có OpenCV và numpy).

```bash
venv/bin/python vision/app.py
```
Mở http://localhost:8765.

Vision chỉ lo việc lấy vật nằm **ngoài khay** bỏ **vào khay**: tìm tâm từng vật, tìm tâm ô đúng hình, rồi quyết định gắp vật nào thả vào ô nào. Với tay máy, nó chỉ quay **đế** (servo 1) tới vật hoặc tới ô, và chỉ quay khi được bấm. Xung hạ, kẹp, thả sẽ nối vào sau.

### Chế độ "Khớp khối 3D" (mặc định)
Chương trình biết trước kích thước khay, ô và vật (`vision/dims.py`) nên không cần học nền, dạy khay hay xác nhận khay rỗng.

- Cần thấy đủ 4 mã trên bàn. Chỉ tìm vật trong vùng 4 mã.
- Chạy được trên nền tối lẫn bàn trắng, không cần chọn: chương trình so mặt bàn với giấy trắng của 4 mã. Thẻ **Tách vật khỏi nền** ghi đang nhận loại nào.
- Trên bàn trắng, vật và khay màu gì cũng được, miễn khác màu mặt bàn. Bóng đổ và chỗ đèn phản chiếu được bỏ qua. Dễ bị sót: vật trắng hoặc xám nhạt; vật, khay màu tím đang chạm tay máy trong ảnh (bị coi là tay máy).
- Mặt bàn bị cháy sáng hoặc ảnh quá tối thì trang hiện cảnh báo; chỉnh **Phơi sáng** ở thẻ **Camera**.
- Khay tự nhận: khít hay rộng, quay chiều nào, tâm 5 ô. Tay hoặc cánh tay che khay thì giữ vị trí cũ.
- Thứ tự chọn vật: vật đứng rời trước (cách vật khác và khay từ 15 mm), rồi tới vật gần ô của nó nhất. Đã chọn thì giữ, không nhảy qua lại.
- Hai khay cùng có mặt thì ưu tiên khay khít. Muốn chọn tay: ô **Khay đang dùng**. Ô đã có vật thì không chọn làm chỗ thả.
- Thẻ **Quyết định** hiện "Sẵn sàng" khi vật và khay đã đứng yên 1 giây.
- Toạ độ mm: gốc là tâm mã 1 (góc dưới bên trái), trục x hướng sang mã 2, trục y hướng lên trên ảnh.

Quyết định cũng có trong http://localhost:8765/api/state, mục `decision`:

| Trường | Nghĩa |
|---|---|
| `ready` | `true` khi gắp được (đã đứng yên) |
| `msg` | trạng thái bằng chữ |
| `pick` | vật cần gắp: `id`, `shape`, `mm` (tâm trên bàn), `px` (tâm mặt trên trong ảnh), `rot` (độ) |
| `place` | ô để thả: `tray` (`khit` / `rong`), `slot`, `mm`, `px`, `rot` |
| `turn` | phải xoay vật thêm bao nhiêu độ để khớp ô, dương là ngược chiều kim đồng hồ |
| `gap` | khoảng trống quanh vật (mm), nhỏ thì kẹp dễ vướng |
| `next`, `skipped` | các vật làm sau, các vật chưa gắp được kèm lý do |

### Quay đế tới vật và tới ô
Cắm cáp USB từ Mac vào cổng COM của ESP32. Đưa tay về tư thế co cao trước khi quay để không quệt vào vật hay khay.

Hiệu chỉnh một lần, ở thẻ **Điều khiển đế**:
1. Bấm **1. Bấm tâm trục đế**, rồi bấm vào tâm trục xoay của đế trên ảnh.
2. Bấm **Quay tới vật** để chọn vật, dùng −/+ (µs) cho kẹp chỉ đúng tâm vật, rồi bấm **2. Lưu điểm**. Hạ kẹp xuống gần vật thì ngắm chuẩn hơn.
3. Dời vật sang chỗ khác rồi làm lại bước 2. Nên có 5 điểm: trái, giữa, phải, gần, xa. Cũng có thể bấm **Bấm vào ảnh để quay tới** rồi bấm vào vật hoặc ô bất kỳ để làm điểm.

| Số điểm đã lưu | Sai số ngang trung bình (mô phỏng, ngắm lệch 1,5 mm) |
|---|---|
| 1 | khoảng 5 mm |
| 3 | khoảng 2 mm |
| 5 | khoảng 1 mm |

- **Quay tới vật** khoá luôn ô đi kèm, nên gắp vật lên rồi bấm **Quay tới ô** vẫn đúng ô đã chọn.
- Bảng trong thẻ ghi xung đế, khoảng cách từ trục đế và sai số ước tính của vật và ô. Khoảng cách này dùng để tra xung vai, khuỷu, cổ tay.
- Vật hoặc ô cần xung ngoài giới hạn của đế thì không quay, và không được chọn trong quyết định.
- **Tự quay tới vật khi Sẵn sàng**: mặc định tắt, mở lại app là tắt. Chỉ để thử, đừng bật khi đang gắp.
- Dời đế, dời mã trên bàn hoặc tháo cánh servo thì bấm **Xoá hết** và làm lại. Dời camera thì không cần.
- Firmware cũ chỉ nhận độ chẵn nên đế có thể lệch tới 2 mm; bản nhận lệnh `u0 <µs>` quay đúng từng µs.
- Điểm hiệu chỉnh lưu trong `vision/config.json`, mục `aim`. Trạng thái có trong `/api/state`, mục `aim`.

### Các chế độ khác và cài đặt chung
Đổi ở ô **Cách tách vật**. Vật được khoanh xanh kèm tên hình, đỏ là chưa rõ hình; khay khoanh xanh lơ.

- **Camera**: chọn camera trong danh sách. Cắm thêm camera USB thì bấm **Tìm camera**. Lựa chọn được nhớ trong `vision/config.json`.
- **Ngưỡng tối** (vật tối trên giấy trắng): vật bị sót thì tăng, giấy bị nhận nhầm thành vật thì giảm. Mặc định 0.8, hợp với vật xám; vật đen dùng được từ 0.6. Đèn nên chiếu đều từ trên xuống, tránh đèn bàn chiếu xiên làm bóng đổ đậm. Bấm **Mặt nạ** để xem chương trình đang thấy gì.
- Chương trình chỉ gọi tên hình khi khớp từ 90%; thấp hơn thì hiện đỏ "Chưa rõ".
- Ở chế độ vật tối trên giấy trắng, vật hoặc khay chạm mép giấy, mép ảnh thì bị bỏ qua.
- **Gán nhãn vật**: bấm **Dừng hình**, bấm vào vật rồi chọn tên hình. Viền sai thì bấm **Vẽ viền**, bấm các góc của vật, bấm đúp để xong (Esc để huỷ). **Hoàn tác** xoá mẫu vừa gán. **Kiểm tra mẫu** cho biết chương trình nhận đúng bao nhiêu mẫu.
- **Dạy khay** (không cần ở chế độ khớp khối 3D): chọn kiểu khay (khít / rộng), bấm vào giữa từng ô rồi chọn hình của ô. Mỗi kiểu dạy một lần. Ô **Khay đang dùng** để tự nhận theo cỡ hoặc chọn tay.
- Mẫu và sơ đồ khay lưu ở `vision/data/`: ảnh, nhãn YOLO, `samples.json`, `trays.json`.
- Lần đầu chạy, macOS hỏi quyền camera cho ứng dụng đang mở terminal (VS Code hoặc Terminal). Lỡ bấm từ chối thì bật lại ở Cài đặt hệ thống → Quyền riêng tư & Bảo mật → Camera.
- Chói quá: ô "Phơi sáng" trong thẻ Camera (10 ms là vừa dưới đèn lớp). App gọi `vision/tools/uvc_ctl` (tự build: `clang -O2 -o vision/tools/uvc_ctl vision/tools/uvc_ctl.c -framework IOKit -framework CoreFoundation`).
- Chưa có camera thì chạy thử bằng ảnh: `venv/bin/python vision/app.py --image anh.png`. Lúc này `config.json` không bị ghi.
- `--port <số>` đổi cổng; `--lan` cho máy khác trong mạng mở được trang; `--data <thư mục>` đổi chỗ lưu mẫu; `--config <file>` đổi file cài đặt.

## Build & nạp
```bash
cd firmware
pio run                 # build cho ESP32-S3 (mặc định)
pio run -e esp32doit-devkit-v1   # build cho board cũ
pio run -t upload       # nạp
pio device monitor      # Serial 115200
./tools/flash_usb.sh    # chờ ESP32 cắm vào, nạp, đọc log khởi động
```
ESP32-S3: cắm cáp vào cổng ghi **COM** (chip CH343, Mac hiện `/dev/cu.usbmodem*`). Board cũ dùng chip CH340: nạp ở 460800 baud (921600 hay lỗi nhiễu). Cắm thẳng vào Mac, qua hub có thể không nhận.

### Tìm tư thế khởi động và Home (cáp USB, giữ giới hạn của tay)
```bash
firmware/tools/tu_the.sh
```
- Bật điện servo là tay về **tư thế khởi động** (park); trước khi tắt nguồn cũng nên về đây. **Home** là tư thế của nút Home.
- Phím: 1–6 chọn khớp; ←/→ hoặc A/D giảm/tăng góc; ↑/↓ đổi bước 1/2/5/10°; G nhập góc.
- P lưu tư thế hiện tại làm khởi động; H lưu làm Home (đều hỏi y/n rồi lưu vào ESP32). K chạy về tư thế khởi động đã lưu, O chạy về Home.
- Space dừng khẩn cấp, R tiếp tục, Q thoát. Không nới giới hạn góc. Mặt bàn thì tự canh (xem **Chặn mặt bàn** ở mục Web điều khiển).

### Điều khiển bằng phím qua cáp USB (không giới hạn góc)
Dùng để thử và hiệu chỉnh từng servo. Cắm ESP32 thẳng vào Mac rồi chạy trong terminal của VS Code:
```bash
firmware/tools/jog.sh              # tốc độ mặc định 30%
firmware/tools/jog.sh --speed 50
```
- Mở ra là nới giới hạn mọi khớp thành 0–180° và tắt chặn mặt bàn. Hai thay đổi này chỉ nằm trong RAM: khởi động lại ESP32 là về như cũ; muốn giữ thì vào tab Hiệu chỉnh trên web, bấm Lưu vào ESP32.
- Phím: 1–6 chọn khớp (đế, vai, khuỷu, gập cổ tay, xoay cổ tay, kẹp); ←/→ hoặc A/D giảm/tăng góc; ↑/↓ đổi bước 1/2/5/10°; G nhập góc; C về 90°; X chế độ xung; S lưu vào ESP32; Space dừng khẩn cấp; R tiếp tục; Q thoát.
- **Thử 1 servo riêng** cắm ở một kênh bất kỳ của PCA9685, ví dụ kênh cuối cùng (15): `firmware/tools/jog.sh --kenh 15`.
  - Mở ra là cấp ngay xung 1500 µs, servo quay về giữa. ←/→ đổi xung (mặc định 30 µs mỗi lần bấm), ↑/↓ đổi bước, B gõ bước tuỳ ý, V gõ tốc độ, G gõ µs, T gõ góc, C về 1500 µs.
  - N: nhả xung khi đứng yên (chống rung). Kênh 0 (đế) bật sẵn, kênh khác tắt.
  - Đo 2 điểm bằng M như chế độ xung bên dưới. A dùng dải vừa tính để đổi góc; S hỏi servo này là khớp nào rồi lưu dải xung vào khớp đó.
  - Space tắt xung (servo thả lỏng), R cấp lại, Q thoát và tắt xung. Ở chế độ này giới hạn góc và chặn mặt bàn giữ nguyên.
- **Chế độ xung (X)**: xuất thẳng xung (µs) ra servo đang chọn, servo giữ nguyên ở xung đó. Dùng để tìm xung ứng với góc thật:
  1. ←/→ (mũi tên) đổi xung, ↑/↓ đổi bước 1/5/10/30/50 µs (mặc định 30), G gõ số µs, C về 1500 µs.
  2. Đo góc sừng servo so với thân servo bằng thước đo góc. Ở 2 chỗ khác nhau (ví dụ 45° và 135°), bấm M rồi gõ góc thật.
  3. Chương trình tính dải xung đúng (xung ở 0° và 180°). Bấm A để áp dụng, X để về chế độ góc, S để lưu vào ESP32.
  4. Lúc lưu, giới hạn góc và chặn mặt bàn được trả về như cũ trước rồi mới lưu. Khớp nào đang nằm ngoài giới hạn cũ sẽ chạy về trong giới hạn.
- Không có giới hạn thì servo có thể đẩy vào chỗ chặn cơ khí: đi bước nhỏ, nghe servo kêu rè hoặc nóng là lùi lại ngay.
- Đóng Serial Monitor và script nạp trước khi chạy, vì mỗi lúc chỉ một chương trình mở được cổng USB.
Từ lần thứ hai có thể nạp qua WiFi, không cần cáp: xem mục **Nạp qua WiFi (OTA)**. Lần đầu vẫn phải nạp bằng cáp, vì bản cũ trên ESP32 chưa có OTA.

## Web điều khiển (V1)
1. Laptop kết nối WiFi **RobotArm**, mật khẩu **12345678**.
2. Mở Chrome/Edge: **http://192.168.4.1**

- Controller điều khiển theo **xung (µs)**, số độ tự tính và hiện dưới mỗi ô (ví dụ "1665 µs = 90°"; chữ vàng là đang chạy). Mỗi khớp có:
  - núm xoay (đế, xoay cổ tay) hoặc thanh trượt (vai, khuỷu, gập cổ tay, kẹp) đi từ xung min tới xung max;
  - ô gõ xung (Enter để chạy) và nút −/+ đi một bước. Cỡ bước ở ô **Bước mỗi lần nhấn** (1–500 µs, mặc định 30, trình duyệt nhớ). PCA9685 chia xung khoảng 5 µs một nấc, nên bước dưới 5 µs có thể servo chưa nhúc nhích.
- Nút: Bắt đầu/Dừng lưu lộ trình, 💾 Lưu vào ESP32, Phát lại, Về mặc định, ⏏ Park, Dừng khẩn cấp/Tiếp tục.
- **Tốc độ chung** (10–100%): áp cho mọi chuyển động, phím bấm và phát lại. Lần đầu chạy tay thật nên để khoảng 30%.
- **Lộ trình**: dừng lưu thì lộ trình chỉ nằm tạm trong RAM, tắt nguồn là mất. Muốn giữ thì bấm **💾 Lưu vào ESP32** (ghi vào flash LittleFS). Nút đổi thành "✓ Đã lưu vào ESP32". Lưu lộ trình mới thì phải bấm lại.
- **Chặn mặt bàn**: mặc định **không chặn** lệnh nào (kéo, gõ xung, phím, Park, phát lại, lệnh `go` và lệnh có số hiệu `#` của chương trình), tự canh để đầu kẹp không chạm bàn. Tay chỉ dừng ở xung min/max của từng khớp.
  - Muốn chặn thì chọn ở tab Hiệu chỉnh → "Chặn mặt bàn": mọi lệnh đều bị chặn ở giới hạn "Đầu kẹp thấp nhất", mặc định 10 mm trên mặt bàn.
  - Khi chặn, ESP32 tính trước cả quãng đường đầu kẹp sẽ đi, từng bước 5 ms. Chỉ cần một điểm trên đường thấp hơn giới hạn là cả lệnh bị bỏ.
  - Nếu tay đang ở dưới giới hạn, lệnh bị chặn chỉ được đi khi không xuống thấp hơn chỗ hiện tại.
- **Trạng thái WiFi** (góc trên phải): tên WiFi, độ mạnh sóng của chính máy đang mở trang (dBm, mạnh / trung bình / yếu), số thiết bị đang vào WiFi của tay.
- **Mất kết nối**:
  - Quá 2,5 giây không nhận được gì từ ESP32 thì trang hiện băng đỏ "Mất kết nối" và tự kết nối lại.
  - Trang gửi tín hiệu `hb` khoảng 3 lần/giây. Nếu ESP32 không nhận được gì quá 2 giây trong lúc đang phát lại (bấm từ web), nó tự dừng phát êm.
  - Chuyển sang tab khác vẫn phát bình thường. Khóa màn hình điện thoại, gập laptop, hoặc trình duyệt cho tab ngủ khi để nền quá lâu thì phát lại sẽ dừng.
- Bàn phím: A/D đế · W/S vươn/thu (IK) · Q/E nâng/hạ (IK) · ↑/↓ gập cổ tay · ←/→ kẹp/nhả · R/T xoay cổ tay. Nhấn một lần thì đế, cổ tay, kẹp đi đúng một bước; giữ phím thì chạy liên tục, thả ra là dừng.
- Xung và độ hiển thị là **lệnh**, ESP32 không đọc được góc thật của servo.
- Tab Vision trên web ESP32: chưa nối. Vision đang chạy riêng trên Mac, xem mục **Vision**.

### Chuyển động mềm
Mỗi khớp chạy theo hồ sơ tốc độ hình thang (tăng tốc, chạy đều, giảm tốc). Nhiều khớp cùng chạy thì tới đích cùng lúc. Góc xuất ra được làm mềm thêm bằng trung bình trượt 160 ms, cập nhật mỗi 5 ms.
Chỉnh ở tab **Hiệu chỉnh** (cột Tốc độ, Gia tốc, tính bằng µs mỗi giây). Tăng gia tốc thì phản ứng nhanh hơn nhưng giật hơn; tay rung khi dừng thì giảm.
Số gốc nằm ở `src/config.h`, mảng `SERVO_DEFAULTS`, mỗi dòng: `byPulse(tên, kênh, xung min, xung max, xung mặc định, xung ở 0°, xung ở 180°, tốc độ µs/s, gia tốc µs/s²)`. Park ở `PARK_US`.

### Tab Hiệu chỉnh
Chỉnh trực tiếp trên web, servo chạy theo ngay, bấm **Lưu vào ESP32** để giữ (lưu trong NVS):
- Từng servo, tất cả bằng µs (số độ hiện dưới ô): xung min/max, mặc định, park, tốc độ, gia tốc. **Tâm 90°** và **Dải 180°** chỉ dùng để đổi xung ra độ, đổi hai số này không làm servo chạy.
- Tần số PWM đo được (để bù sai số thạch anh PCA9685).
- Điểm 0 và chiều của vai, khuỷu, gập cổ tay (để IK và mô hình 3D khớp tay thật).
- Chặn mặt bàn: có chặn hay không (mặc định không), và độ cao thấp nhất của đầu kẹp khi chọn chặn.
- **Chống rung đế** (chỉ tác động khi đế ở 30–160°, gần min/max luôn giữ):
  - 0: luôn giữ lực;
  - 1 (mặc định): giảm lực khi sắp tới đích, đứng yên thì nhả hẳn sau khoảng 0,6 giây;
  - 2: như 1, thêm giữ nhẹ trong lúc xoay. Đế còn rung khi xoay thì thử mức này; xoay giật hơn thì về 1.
  - Lúc nhả lực, đế đứng nhờ ma sát hộp số: đẩy tay vào thì đế có thể lệch, ra lệnh mới là chạy về đúng góc.

"Số gốc trong code" nạp lại số trong `config.h` (chỉ giữ khi bấm Lưu).

### Bộ bù (tab Hiệu chỉnh, thẻ cuối)
Servo không báo được góc thật, nên đây là bù vòng hở: ESP32 cộng thêm một góc vào lệnh trước khi xuất xung. Mặc định mọi hệ số bằng 0, tức là chưa bù gì cho tới khi bạn đo.
- **Bù trọng lực** (vai, khuỷu, gập cổ tay): tay bị trĩu xuống vì sức nặng của chính nó, vươn càng xa càng trĩu. ESP32 tính mô-men trọng lực theo tư thế rồi bù tỉ lệ thuận.
  - Cách đo: bấm **Đưa tay tới tư thế đo**, đo góc nghiêng 3 khâu bằng điện thoại, bấm **Tính bù từ số đo**. Đo lại lần 2: lệch dưới 1° là được.
  - Khối lượng ước lượng của từng khâu nằm ở `config.h` (`MASS_*`, `HAND_COM_MM`). Chỉ cần đúng tỉ lệ tương đối, độ lớn sẽ tự khớp khi đo.
- **Bù ở 45° / 135°** (từng servo): sửa chỗ servo không thẳng hàng giữa dải. Bù nội suy tuyến tính, bằng 0 ở 0°, 90°, 180°.
- **Khe hở** (từng servo): servo đổi chiều thì bù thêm nửa khe hở theo chiều đang chạy.
- Phần bù thay đổi từ từ, tối đa 60°/s, nên sửa thông số không làm servo nhảy. Bỏ dấu "Bật bộ bù" để so sánh có bù và không bù.
- Mô hình 3D và góc hiển thị vẫn là góc lệnh. Cột "Đang bù" cho biết đang cộng thêm bao nhiêu độ.
- Góc xuất ra servo (lệnh + bù) luôn bị kẹp trong min/max của servo đó. Đứng sát giới hạn thì phần bù bị cắt bớt (cột "Đang bù" hiện đúng phần còn lại).

### Park: bật và tắt an toàn
- Tư thế park chỉnh ở cột **Park** trong tab Hiệu chỉnh. Mặc định (đế → kẹp): 1665/1500/820/1450/1700/1292 µs.
- Trước khi tắt nguồn: bấm **⏏ Park** (hoặc lệnh `park`). Tay về park êm, có dòng "Da ve tu the park - co the tat nguon" thì tắt.
- Bật nguồn: servo được đưa thẳng về tư thế park. Lúc này chưa biết góc cũ nên không chạy êm được, vì vậy nên park trước khi tắt để lúc bật không bị giật.
- ESP32 khởi động lại khi servo vẫn có điện (nút EN, nạp OTA): servo giữ nguyên tư thế, vì PCA9685 vẫn giữ xung.

### Nạp qua WiFi (OTA)
1. Build: nút ✓ PlatformIO trong VS Code, hoặc `pio run`. File cần nạp: `firmware/.pio/build/esp32s3/firmware.bin` (board cũ: `.pio/build/esp32doit-devkit-v1/firmware.bin`). Tab Cập nhật từ chối file build cho chip khác.
2. Laptop vào WiFi **RobotArm**, mở http://192.168.4.1, tab **Cập nhật**.
3. Nhập mật khẩu nạp **2712**, chọn file, bấm **Nạp firmware**.

- Tay phải đứng yên: không phát lại, không lưu lộ trình, không dừng khẩn cấp. Trong lúc nạp, các nút điều khiển bị khóa.
- Nạp xong ESP32 tự khởi động lại, WiFi tắt vài giây rồi trang tự kết nối lại, tự tải lại và báo build mới. Trang cũ không điều khiển được firmware mới: nạp bằng cáp hoặc nạp lên từ bản trước 2026-12-23 19:00 thì tự bấm ⌘R. Laptop không tự vào lại WiFi RobotArm thì vào tay.
- Hiệu chỉnh và lộ trình đã lưu vào ESP32 thì còn. Phần chưa lưu sẽ mất; tab Cập nhật có dòng cảnh báo vàng khi còn thứ chưa lưu.
- Nạp hỏng giữa chừng (mất WiFi, file sai) thì ESP32 vẫn chạy bản cũ. Bản mới lỗi không vào được web thì nạp lại bằng cáp.
- Sai mật khẩu 5 lần thì khóa nạp 1 phút. Mật khẩu ở `config.h` (`OTA_PASS`).
- Firmware hiện khoảng 950–990 KB. Chỗ trống: S3 6.400 KB, board cũ 1.280 KB.

### Xem thử khi chưa có ESP32
Mở `docs/web_preview.html` bằng Chrome/Edge: trang tự giả lập ESP32 (góc trên phải hiện "Mô phỏng").
Sau khi sửa `config.h` hoặc `web_page.h`, chạy lại: `python3 firmware/tools/make_preview.py`.

Lệnh Serial: `pc <kênh 0–15> <µs>` (xung thô ra một kênh PCA9685 bất kỳ, `0` để tắt), `pw <servo> <µs>` (xung thô 400–2800 µs để hiệu chỉnh, `pw <servo> 0` hoặc lệnh chuyển động bất kỳ để thoát), `pn 0` (đang xuất xung thô ở đế thì nhả lực từ từ), `u<servo> <µs>` (chạy êm tới xung, trang web dùng lệnh này), `mu <đế> <gập> <xoay> <kẹp> <dr> <dz>` (một nhịp phím: 4 số đầu là µs, 2 số sau là mm), `s<servo> <góc>`, `j<servo> <delta độ>`, `ik <dr> <dz>`, `home`, `park`, `estop`, `resume`, `rec_start`, `rec_stop`, `path_save`, `play`, `play_stop`, `spd <10-100>`, `?`.

Lệnh cho chương trình: `go x y z [góc kẹp|a] [xoay]` (mm tính từ mặt bàn, x ra trước, y sang trái; không ghi góc kẹp hoặc `a` thì tự chọn góc gần −90° nhất), `grip <0–100>` (% độ mở kẹp). Thêm số hiệu `#<số> ` trước `go`, `grip`, `home`, `park`, `estop`, `resume` thì ESP32 trả `@{"id":số,"st":"ack|done|err","msg":"..."}` (ack = bắt đầu chạy, done = tới nơi, err = lỗi kèm lý do). Thư viện Python: `vision/arm.py` (`Arm().go(200, 0, 50)`), chạy thử: `venv/bin/python vision/arm.py go 200 0 50`.

Lệnh hiệu chỉnh: `cal <servo> pul <xung0> <xung180>`, `cal <servo> lim <min> <max>`, `cal <servo> home|park|vel|acc <giá trị>` (theo độ), `calu <servo> lim|home|park|vel|acc|pul ...` (như trên nhưng theo µs; `calu ... pul` giữ nguyên xung min/max/park và chỗ servo đang đứng), `calg osc <Hz>`, `calg kin <0-2> <góc 0> <1|-1>`, `calg floor <mm>`, `calg guard <0|1>` (chặn mặt bàn, mặc định 0), `calg calm <0|1|2>` (chống rung đế), `cal_save`, `cal_load`, `cal_default`.

Lệnh bộ bù: `calg comp <0|1>`, `calg sag <0-2> <độ>` (võng khi vươn ngang của vai/khuỷu/gập cổ tay), `cal <servo> lin <bù 45°> <bù 135°>`, `cal <servo> gap <độ>`.
