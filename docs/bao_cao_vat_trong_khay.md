# Báo cáo kiểm tra lỗi vật trong khay (2026-12-20)

Giai đoạn: chỉ kiểm tra code và viết test tái hiện. Chưa sửa code production.

## 1. Pipeline nhận diện hiện tại (`vision/app.py`, mỗi khung hình)

```
ảnh camera → khử nhiễu → dò 4 mã ArUco → vùng làm việc (bao lồi 4 mã)
  → bg.detect: so màu Lab từng điểm với nền (ngưỡng 10), luật bóng đổ, bright_only, bỏ màu tím
      → extract: lọc min_area và mức lõi (p90 điểm số ≥ 1,3)
  → TrayWatch: detect_trays (vùng trắng > 165) → rectify → find_slots → ghép tên ô theo LAYOUT
  → TrayLearner: khay đứng yên 3 s → bg.absorb chép vùng khay vào nền
  → not_tray (bỏ mảng ≥ 35% diện tích khay) → split_tray → classify / face_rescue
  → bỏ vật trùng mã → tracker (khoá vật) → add_faces
  → in_trays (gán khay, ô) → occupancy (đếm vật mỗi khay)
```

`occupancy` chỉ đếm vật đã có trong `objs`. Không có bước nào xem trực tiếp từng ô.

## 2. Nguyên nhân đã xác nhận

1. **Vật cùng màu, cùng bề mặt với khay không vào `objs`.**
   - Trong vùng vật, p90 điểm tách nền chỉ khoảng 1,0–1,1; chỉ 8–24% diện tích vượt ngưỡng 1.
   - Vì vậy vật bị loại ở `seg.py:171` (min_area) và `seg.py:174` (mức lõi 1,3). Ngưỡng màu Lab 10 nằm ở `bg.py:78`.
   - Đối chứng: vật xám 120 đặt cùng chỗ thì được nhận đúng ô. Lỗi nằm ở độ tương phản, không nằm ở phần ghép ô.
2. **Vật bị học vào nền khi khay ở tư thế mới** (dịch hoặc xoay khay khi đang có vật, hoặc đặt khay đã có vật sẵn).
   - Vị trí trong code: `slots.py:418-421` (`known`) và `slots.py:479-493` (`absorb`).
   - Bằng chứng: sau khi dịch khay 60 px và xoay 15°, nền tại chỗ vật chỉ còn lệch 1,3 mức xám, nghĩa là vật đã thành nền.
   - Vật đứng yên trong khay KHÔNG đổi tư thế thì không bị học vào nền (nền vẫn lệch khoảng 19 mức sau 5 s).
3. **Khay rỗng đứng yên có khi mất tới 5,9 s mới được học vào nền.**
   - `slots.py:473` lấy tâm khay bằng trung bình các đỉnh bao lồi, nên tâm nhảy hơn 20 px giữa các khung và đồng hồ 3 s bị đặt lại.
   - Trong lúc khay chưa được học, khay và vật dính thành một mảng to, bị `not_tray` bỏ (`slots.py:366-378`).
4. **`detect_trays` gộp vật nhô ra hoặc mã ArUco vào khay.**
   - Ảnh raw12: viền khay ra 677×229. Ảnh raw15: 800×252. Khay thật khoảng 645×160.
   - Hậu quả: tư thế khay sai, nên vị trí ô cũng sai.
5. **Xoay khay 180° trong dưới 2 s thì tên ô bị lật** (`slots.py:327`, `slots.py:338`).
6. **Luật bóng đổ (`bg.py:84`): chưa xác nhận được.** Vật tổng hợp không có mặt bên xám, nên tắt luật này không đổi kết quả.

## 3. Test đã viết và kết quả

Các file nằm trong `tests/vision/repro/`. Tên không theo dạng `*_test.py` để `run_all.sh` không bị đỏ.

### `tray_synth_repro.py`: 3/13 đạt, 10 ca tái hiện lỗi

Dùng khay thật `tray_strip.png` cộng vật trắng cùng màu, chạy đúng chuỗi xử lý của app.

| Ca | Kết quả |
|---|---|
| 1 Khay trống → 0 vật | Đạt |
| 2 Một vật cùng màu | Lỗi: báo 0 vật |
| 3 Hai vật cùng màu | Lỗi: báo 0 vật |
| 4 Bốn vật cùng màu | Lỗi: báo 0 vật |
| 5a Khe hở 1 px | Lỗi: báo 0 vật |
| 5b Khe hở 6 px | Lỗi: báo 0 vật |
| 6 Bóng đổ nhẹ | Lỗi: báo 0 vật |
| 7 Vật lệch tâm ô 0,3 r | Lỗi: báo 0 vật |
| Đối chứng: vật xám | Đạt |
| 8 Lấy vật ra (vật xám) | Đạt |
| 9 Dịch và xoay khay khi đang có vật | Lỗi: vật bị học vào nền |
| 10 Xoay khay 180° nhanh | Lỗi: tên ô bị lật |
| 11 Khay được học trong ≤ 3,5 s | Lỗi: có lần mất 5,6–5,9 s |

### `tray_real_repro.py`: 13/16 đạt, 3 ca tái hiện lỗi

- R1: kích thước khay sai ở raw12 và raw15.
- R2: nền thảm trống cộng ảnh raw14. Khay được học vào nền kèm vật, nên khay có trụ tròn vẫn báo trống.
- R3 (thử nghiệm, không tính điểm): so từng ô với một mẫu ô rỗng dùng chung lấy từ ảnh khác thì KHÔNG tách được. Ô có vật ra 0,67–1,04, ô rỗng ra 0,41–0,93.

### Dữ liệu thêm mới (không ghi đè file cũ)

Thư mục `tests/vision/data/real/`:
- `2026-12-20_raw7.png` … `2026-12-20_raw15.png`: ảnh thật chụp ngày 2026-12-20;
- `2026-12-20_nen_trong.png`: nền thảm trống.

## 4. Chưa test được vì thiếu ảnh hoặc dữ liệu

- Cặp ảnh thật của cùng một khay ở cùng tư thế: một ảnh khay rỗng, một ảnh có vật.
- Bóng đổ thật và mặt bên của vật thật (để xác nhận vai trò luật bóng đổ).
- Khe hở thật của khay khít và khay rộng; chưa biết ảnh nào là khay nào.
- Lấy vật cùng màu ra khỏi khay: chưa test được vì vật này hiện chưa bao giờ được nhận.
- Nhãn "ô có vật" trên ảnh thật là đọc bằng mắt, cần Nam xác nhận. Ô tam giác ở raw13 và raw14 chưa chắc nên đã bỏ ra khỏi test.

## 5. Đề xuất `slot_state()`

- Mỗi khay giữ ảnh khay rỗng đã duỗi thẳng (`rectify`) ở chính tư thế hiện tại, lấy lúc khay được học khi còn rỗng.
- Mỗi khung, so từng ô của ảnh hiện tại với ảnh rỗng đó. Dùng độ dốc và độ chênh sáng trong đa giác ô, không dùng ngưỡng màu 10 của phần tách nền.
- Mỗi ô có trạng thái rỗng / có vật / chưa rõ, có trễ để không nhảy qua lại. Ô bị tay che thì giữ trạng thái cũ.
- Khi khay đổi tư thế: giữ trạng thái ô cũ và không chép vật vào nền. Ô nào được thấy rỗng lại thì cập nhật ảnh rỗng của ô đó.
- `occupancy` lấy kết quả từ `slot_state`; vật trong `objs` vẫn dùng như cũ.
- Sửa kèm:
  - lấy tâm khay theo `tray_pose`;
  - lọc mã ArUco và phần vật nhô ra khỏi viền khay;
  - chống lật tên ô khi khay xoay 180°.

## 6. File dự kiến sửa ở giai đoạn sau

- `vision/slots.py`: thêm `slot_state`; sửa `TrayLearner`, `TrayWatch`, `detect_trays`, `occupancy`.
- `vision/app.py`: chỉ thêm lời gọi `slot_state`, không đổi giao diện.
- `tests/vision/repro/*`: đổi thành `*_test.py` sau khi sửa xong.
- Không đụng: shape classifier, ArUco, tracker khoá vật, giao diện web.

Chờ Nam xác nhận trước khi sửa code production.

---

# Kết quả sửa (2026-12-20 tối)

## Cách giải quyết từng lỗi

| Lỗi | Cách sửa | File |
|---|---|---|
| A. Vật trắng cùng màu khay | So từng ô với ảnh **khay rỗng của chính khay đó** (đã duỗi thẳng, cùng tư thế): sai khác độ sáng + độ dốc, ngưỡng tự theo nhiễu, căn chỉnh ECC (xoay + dời). Mảng thay đổi nằm ngoài ô (vật cao nhìn xiên, quả cầu) được gán cho ô gần nhất. Ô có vật mà không tách được vật thì sinh vật "theo ô". | `vision/traystate.py` (mới), `slots.slot_objects` |
| B. Dời/xoay khay khi có vật | Chỉ học khay vào nền khi đã xác nhận rỗng. Khi khay dời, vùng ô đang có vật được vẽ lại bằng ảnh rỗng (`ts.composite`, biến đổi affine ngược từ ảnh duỗi về ảnh camera), không bao giờ chép ảnh hiện tại. Dời xa (> 15 px hoặc > 8°) thì chỉ các ô đang trống lấy lại ảnh rỗng theo ánh sáng mới. | `slots.TrayLearner`, `traystate.resettle` |
| C. Tâm khay nhảy | Tâm và góc theo hình chữ nhật khớp (`tray_pose`), không dùng trung bình đỉnh bao lồi. Khay rỗng được học đúng sau 3,1 s ở mọi lần chạy. | `slots.TrayLearner` |
| D. Khay gộp vật/ArUco | Bỏ vùng mã ArUco (phóng 1,9 lần) trước khi tách khay; khớp hình chữ nhật bằng mép trong (phân vị 30% khoảng cách tới tâm), nên phần vật nhô ra không kéo lệch khay. raw12: 677×229 → 633×151; raw15: 800×252 → 650×161. | `slots.detect_trays`, `tight_hull`, `rect_fit` |
| E. Xoay 180° lật tên ô | Khi khay đã có ảnh tham chiếu, chiều khay được chọn bằng so ảnh (giữ chiều cũ nếu chênh không rõ). Vị trí và tên ô lấy theo ảnh tham chiếu, không theo lần tìm ô mới. | `slots.TrayWatch.orient_item`, `traystate.pick_flip` |
| F. Khay + vật dính một mảng | Khay chưa xác nhận: các ô là `unknown` (không báo "trống"), không học nền, bỏ các mảnh vỡ nằm trong khay (tránh đoán hình vô ích). | `slots.foreground_trays`, `not_tray`, `occupancy` |

Thêm:
- Nút **"Khay đang rỗng (xác nhận)"** trên trang vision (`/api/tray/empty`).
- Trạng thái từng ô hiện trên trang và trên ảnh: ô xám = chưa rõ, ô cam = có vật, cam kèm "?" = có vật chưa rõ hình.
- Tay che khay thì khay và trạng thái ô được giữ (ghi "bị che") khi khay còn lộ ≥ 25%. Nhấc khay đi hẳn thì bỏ ngay.

## File đã sửa
- `vision/traystate.py` (mới)
- `vision/slots.py`: `detect_trays`, `tight_hull`, `rect_fit` mới, `TrayWatch`, `TrayLearner`, `in_trays`, `not_tray`, `occupancy`; thêm `slot_objects`, `trust_slot_shapes`, `remember_fits`, `foreground_trays`.
- `vision/app.py`: truyền vị trí mã ArUco; gọi các hàm mới; `/api/tray/empty`; `/api/state` thêm `confirmed`, `covered`, `slot_state`, `slot_shape`; bỏ track của vật theo ô khi khay đang dời.
- `vision/draw.py`: vẽ trạng thái ô.
- `vision/web.html`: dòng trạng thái khay, nút xác nhận.
- Không đụng: bộ phân loại hình, ArUco, bộ khoá vật (`track.py`), ESP32.

## Test
| Nhóm | Kết quả |
|---|---|
| `tray_live_test.py` (mới, 8 bước ảnh thật của Nam) | Đạt hết: trống; 1 vật; 4 vật; quả cầu khay rộng; tay che (giữ số 1–4); lấy cầu ra; dời + xoay; xoay 180° |
| `tray_state_test.py` (mới, giả lập 12 ca) | Đạt hết: khay rỗng, vật xám, vật trắng, vật nằm sâu, dời + xoay (nền không nuốt vật: lệch 2,2 so với khay rỗng, 52,6 so với ảnh có vật), 180°, lấy ra, chuyển khay A → B, vật chưa rõ hình, khay chưa xác nhận |
| `traylearn_test.py` (sửa) | Đạt. Thêm bước xác nhận; thêm ca "chưa xác nhận thì không học nền, ô unknown"; không bỏ ca cũ nào |
| Repro giả lập | 13/13 đạt (trước khi sửa: 3/13) |
| Repro ảnh thật | 14/16 (trước: 13/16). 2 ca R2 còn đỏ: khay đặt đã có vật, chưa từng được thấy rỗng. Theo spec mới, app phải báo `unknown` và không học nền, nên mong đợi cũ của test này không còn đúng. Test được giữ nguyên. |
| `run_all.sh` vision / host / tools | Đạt hết |
| `run_all.sh` web | 1 lượt `comp #2` lỗi, có từ trước, không liên quan vision |

## Còn tồn tại
- Khay đặt xuống **đã có vật sẵn** và chưa từng được thấy rỗng: không thể tự biết ô nào có vật (đã thử đo độ sáng, độ dốc trong lòng ô trên ảnh thật, không tách được). App báo `unknown` cho tới khi bấm xác nhận lúc khay rỗng.
- Khay dời xa: ô **trước đó trống** lấy lại ảnh rỗng ở chỗ mới. Nếu đúng lúc dời có người thả vật vào ô trống đó thì vật bị coi là nền.
- Tên hình của vật trong ô đôi khi là "chưa rõ" (không gán bừa). Số thứ tự các vật trong khay đổi sau mỗi lần dời khay.
- Ngưỡng (0,25 / 0,10 điểm ô; nhiễu 8) mới chỉnh trên 1 buổi ánh sáng, 1 vị trí camera.
- App chạy khoảng 3–5 khung/giây lúc thử. Lý do: mảnh ma gần chân đế tay máy (ảnh nền lưu lúc 05:03 đã cũ) bị đoán hình ở mọi khung. Học lại nền trên thảm trống sẽ hết. Phần khay mới tốn khoảng 30–40 ms mỗi khung cho 2 khay.

## Cần Nam thử bằng camera thật
1. "Nhận diện lại nền" khi thảm trống. Đặt 2 khay rỗng, bấm **"Khay đang rỗng (xác nhận)"**, chờ 3 s.
2. Thả lần lượt từng vật trắng vào ô: trang phải báo đúng ô có vật.
3. Dời và xoay khay khi đang có vật; xoay 180°; xem tên ô có đi theo khay không.
4. Lấy vật ra: ô phải về "trống".
5. Chuyển vật từ khay này sang khay kia.
6. Đổi ánh sáng (bật/tắt đèn) khi khay đứng yên: xem có báo nhầm không.
