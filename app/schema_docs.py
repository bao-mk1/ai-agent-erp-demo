SCHEMA_DOCS: str = """
DATA DICTIONARY — DATA LAKE CMC

1. bravo_sales
Chứng từ bán hàng từ BRAVO ERP. Trong môi trường demo, đây là dữ liệu mô phỏng.
- ngay_ct: ngày chứng từ bán hàng.
- kenh: kênh bán hàng, thuộc một trong: OEM, Phân phối, Quốc Tế, Dự án.
- doanh_thu: doanh thu, đơn vị VND.
- tien_von: tiền vốn, đơn vị VND.
- lai_gop: lãi gộp, đơn vị VND.
- so_luong_m2: số mét vuông gạch bán ra.
- kich_thuoc: kích thước gạch, ví dụ 60x60.
Quy ước: Doanh thu công ty = SUM(doanh_thu). “Lũy kế” là cộng dồn từ ngày 01/01
của năm đến ngày được hỏi. “Cùng kỳ” là cùng khoảng ngày của năm trước.

2. tk_checklist
Đầu việc thiết kế theo tháng của Phòng Thiết kế, nguồn từ file Excel phòng ban upload.
- row_id: mã dòng, dùng để nối sang tk_checklist_nguoi.
- tong_thuc_hien: số mẫu đã thực hiện.
- sl_yeu_cau: số yêu cầu.
- kenh: kênh, gồm OEM, Phân phối, Quốc Tế, Dự án.
- xuong: loại xương gạch, ví dụ Porcelain, Granite, Ceramic, Semi.
- men_hieu_ung: loại men hoặc hiệu ứng bề mặt.
Các cột còn lại mô tả kỳ báo cáo và thuộc tính của đầu việc; xem schema thực tế do
get_schema cung cấp trước khi viết SQL.

3. tk_checklist_nguoi
Chi tiết số mẫu theo từng người thực hiện.
- row_id: khóa nối với tk_checklist.row_id.
- nguoi_thuc_hien: tên người thực hiện.
- so_luong: số mẫu người đó thực hiện cho đầu việc tương ứng.
Quy ước: năng suất nhân sự = SUM(so_luong) GROUP BY nguoi_thuc_hien.

4. tk_tong_hop
Bảng tổng hợp chỉ tiêu theo tháng, lấy từ sheet OUT_Tong hop.
- khoi_chi_tieu: tên khối chỉ tiêu. Các khối hiện có:
  * 'SỐ LƯỢNG MẪU THIẾT KẾ CHO CÁC KÊNH 2026' — số mẫu thiết kế thực hiện theo kênh
    (dùng cho câu "phòng thiết kế làm bao nhiêu mẫu theo kênh").
  * 'SỐ LƯỢNG MẪU ĐƯA VÀO SẢN XUẤT 2026' — số mẫu được duyệt đưa vào sản xuất.
  * 'SỐ LƯỢNG PHỐI CẢNH THỰC HIỆN CHO CÁC KÊNH 2026' — số phối cảnh 3D/tờ rơi.
  * 'Năng suất thiết kế theo tháng (số mẫu/phối cảnh)' — chi_tieu là TÊN NGƯỜI,
    gia_tri = số mẫu người đó làm trong tháng.
  * 'TIẾN ĐỘ ĐẦU VIỆC THEO THÁNG' — tổng/hoàn thành/đang triển khai/tỷ lệ.
  * 'HIỆU SUẤT CHUYỂN ĐỔI: YÊU CẦU → THỰC HIỆN → SẢN XUẤT'.
- chi_tieu: tên chỉ tiêu hoặc kênh; có cả dòng tổng mang giá trị “TỔNG”.
- Các cột kỳ/tháng và giá trị: thể hiện kỳ báo cáo cùng số liệu của chỉ tiêu; xem
  schema thực tế trước khi truy vấn.
Quy ước: khi SUM theo kênh phải loại dòng tổng bằng điều kiện chi_tieu <> 'TỔNG'
để tránh cộng trùng.

5. tk_nhan_su
Danh sách nhân sự Phòng Thiết kế.
- trang_thai: trạng thái nhân sự; trang_thai = 'ON' nghĩa là đang làm việc.
- Các cột còn lại chứa thông tin định danh và nghiệp vụ nhân sự; xem schema thực tế
  trước khi truy vấn.

6. dm_uploads
Nhật ký các file phòng ban đã upload.
- Các cột tên file, phòng ban và thời gian upload: dùng để xác định nguồn, đơn vị và
  thời điểm cập nhật dữ liệu. Xem schema thực tế để lấy đúng tên cột.
Quy ước: dùng bảng này để trả lời câu hỏi “số liệu cập nhật lần cuối khi nào”.
"""
