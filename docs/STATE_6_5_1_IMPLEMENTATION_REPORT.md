# State 6.5.1 — Judge0 Infrastructure & Sandbox Qualification

**PASS cho MVP Python 3/C++17 · 13/12/2026 · `feat/state-6-coding-workspace`**

Ubuntu, SSH, Docker và cgroup v1 đã được xác minh. Hai runtime thuộc MVP đã duyệt, Python 3 và C++17, đều chạy được trên Judge0 CE 1.13.1 qua tunnel SSH host-only. Lượt kiểm thử dùng client mô phỏng Worker. Việc tích hợp tiến trình Worker của ứng dụng chờ phase sau và State 6.5.2 chờ review.

## Audit và đồng bộ ngôn ngữ MVP

| Thành phần | Quyết định và bằng chứng |
| --- | --- |
| Database State 6.3.1 | Giữ constraint và dữ liệu lịch sử của revision `6a03`. Những phiên bản đã publish tiếp tục sử dụng cùng ID. Catalog chỉ đọc starter của hai profile hoạt động bằng SQL allowlist. Test chạy CatalogService dưới API role trên phiên bản có cả bốn profile và xác minh kết quả chỉ có hai starter. |
| Seed State 6.3.3 | Seed mới tạo 16 language records, giữ 8 bài, 24 public cases và 64 hidden cases. Bộ Golden vẫn dùng hai source gốc Python và C++ để chạy 176 lượt kiểm tra reference và 16 lượt chạy thử starter. Khi so khớp phiên bản cũ, seed chỉ so sánh hai profile hoạt động. |
| API contracts State 6.3.2–6.3.4 | Schema public giới hạn enum ở `python3` và `cpp17`. Giữ trường response, Account JWT, `private, no-store`, quyền API/Worker/Content và kiểm tra dữ liệu riêng tư. |
| Workspace State 6.4 | Monaco tiếp tục dùng grammar Python và C++. Selector ưu tiên C++17 và chỉ hiện hai ngôn ngữ MVP. Parser vẫn mở được bài nếu API cũ trả thêm hai profile lịch sử, như fixture Playwright kiểm tra. |
| Bản nháp State 6.4 | Vẫn dùng khóa theo tài khoản, bài, phiên bản và ngôn ngữ. Unit test xác minh thao tác lưu và reset profile hiện hành giữ nguyên khóa C++20 và C++23 trong trình duyệt. |

## Regression

- Backend Auth và Practice trên PostgreSQL 16.16 loopback riêng với Golden bundle đã ghim. **72 passed**. Test cluster đã dừng sau khi hoàn tất.
- Frontend Vitest **68 passed**, TypeScript lint và production build đều đạt. Vite vẫn báo cảnh báo kích thước chunk Monaco.
- Playwright mock trên Microsoft Edge báo **18 ca đạt** trước khi tiến trình teardown bị kẹt. Lượt chạy lại riêng Coding Practice kết thúc mã 0 với **3 passed**, gồm Workspace desktop, tablet và mobile nhận phản hồi API cũ.
- Playwright live-stack trên Microsoft Edge **1 passed** (21,4 giây) cho ca `real Practice catalog, account boundary and unavailable database`. Stack loopback dùng PostgreSQL 16 riêng, Mailpit, email worker, hai FastAPI instance và Vite dev. Ca thử xác minh email qua Mailpit, chặn request ẩn danh, duyệt đủ 8 bài Golden, kiểm tra public examples, xác nhận API và Workspace chỉ cung cấp Python 3/C++17, khôi phục bản nháp và nhận HTTP 503 khi Practice không khả dụng. Backend lỗi dùng giá trị DSN vô hiệu tường minh đã được xác minh. Lượt trước dùng biến rỗng mà PowerShell bỏ khỏi môi trường, nên bằng chứng 503 được lấy từ lượt chạy lại. Stack riêng đã dừng sau kiểm thử.

## Kết quả kiểm tra trước reboot

| Hạng mục | Kết quả | Bằng chứng |
| --- | --- | --- |
| Ubuntu trên VDI | PASS | Ubuntu Server 22.04.5 LTS amd64, kernel `5.15.0-208-generic`, ISO đã tháo, boot từ ổ đĩa. |
| Tài nguyên | PASS | 4 vCPU, 3,8 GiB RAM khả dụng cho guest, VDI 50 GiB, `/dev/sda2` ext4 trên `/`, còn 39 GiB. |
| SSH riêng | PASS | Đăng nhập bằng khóa với host key đã ghim. Thử không có khóa bị từ chối, chỉ chấp nhận public key. VirtualBox chuyển tiếp `127.0.0.1:12222` đến cổng 22 của guest. |
| Docker trước chuyển đổi | PASS | `systemctl is-active ssh docker` trả về active cho cả hai. Docker 29.10.2, Compose v5.8.1. |
| Sao lưu GRUB | PASS | Đối chiếu SHA-256 của `grub`, `grub.d/init-select.cfg` và `grub.cfg` tại `~/judge0-qualification/recovery-before-v1/`. `cmp` cho hai file chính và `grub-script-check` đều thành công. |
| Áp dụng cgroup v1 | PASS | Boot ID đã đổi. `/proc/cmdline` chứa `systemd.unified_cgroup_hierarchy=0`. `/sys/fs/cgroup` là `tmpfs` với các mount controller kiểu `cgroup`. Journal xác nhận kiểm tra GRUB trước reboot. |
| Controller và Docker sau chuyển đổi | PASS | `findmnt` xác nhận mount `cpu,cpuacct`, `memory` và `pids`. SSH và Docker active với 4 vCPU, 3,8 GiB RAM và 39 GiB trống. Journal Docker xác nhận daemon khởi tạo ở chế độ cgroup v1. Kết quả quota nằm trong mục Runtime và sandbox. |

## Thay đổi GRUB và phục hồi

Script `~/judge0-qualification/prepare-cgroup.sh` trong guest đã qua `bash -n`. Khi chạy bằng sudo, script kiểm tra hostname, UUID root, cgroup hiện hành và trạng thái container. Script sao lưu thêm bản thuộc root trong `/root/judge0-grub-*`, ghi tên thư mục vào journal với tag `dsa-grub`, tạo `/etc/default/grub.d/90-dsa-judge0-cgroup.cfg` để nối `systemd.unified_cgroup_hierarchy=0`, chạy `update-grub` và kiểm tra cấu hình trước reboot. [Hướng dẫn Judge0](https://github.com/judge0/judge0/releases/tag/v1.13.1) · [Vòng đời cgroup v1 trong Docker](https://docs.docker.com/engine/deprecated/)

Journal ghi bản sao thuộc root tại `/root/judge0-grub-drxGxNkB`. Lần boot đã xác minh đi thẳng từ VDI với 4 vCPU.

1. Nếu gặp watchdog, kiểm tra console và thử pause/resume. Nếu cần, tắt guest an toàn và boot tạm với 1 vCPU như lần phục hồi trước. Trả lại 4 vCPU và kiểm tra lại trước khi chạy qualification.
2. Nếu cần phục hồi cgroup, mở menu GRUB bằng Shift trên VM BIOS, nhấn **e**, bỏ riêng tham số vừa thêm trên dòng linux và boot một lần bằng **Ctrl+X**. Khi đã vào guest, chuyển riêng drop-in trên ra ngoài `/etc/default/grub.d/`, chạy `sudo update-grub`, kiểm tra `sudo grub-script-check /boot/grub/grub.cfg` và reboot.
3. Nếu không vào được GRUB, dùng phiên live ISO Ubuntu 22.04.5 với kernel HWE. Xác minh UUID root của VDI và hostname trước khi mount để phục hồi. Đối chiếu `SHA256SUMS` của bản sao thuộc root trước khi phục hồi `/boot/grub/grub.cfg` và đưa drop-in ra khỏi thư mục GRUB. Tháo ISO, boot từ VDI và xác minh SSH, cgroup và Docker.

## Release, image và mạng

GitHub API trả về Judge0 CE `v1.13.1`. Bản này vá CVE-2024-28185, CVE-2024-28189 và CVE-2024-29021. Archive tải về VM đã qua `unzip -tq`, SHA-256 đo được là `d83f002c98f2c3935fc4fec3abcb863191e7c863ffcd202401d03a8f7e1fa513`. GitHub không cung cấp digest cho asset này trong API đã kiểm tra. [Release](https://github.com/judge0/judge0/releases/tag/v1.13.1) · [Security advisories](https://github.com/judge0/judge0/security/advisories)

Nội dung manifest và config khớp digest registry cho Linux amd64. Sau khi tải, `docker image inspect` xác nhận cả ba image có đúng kiến trúc và digest. Compose khởi động các lượt thử từ digest đã ghim với `--pull never`.

| Ứng viên | Digest manifest Linux amd64 |
| --- | --- |
| Judge0 CE 1.13.1 | `sha256:6b5d6a66aa19a8e878a52ea3c6a560afc1086734d96e2885b561fd5c6018f082` |
| PostgreSQL 16.16 Alpine | `sha256:5d522d0586817f1c679d9ae2c1952fc2989fefe65d48738982b48501c558f6ee` |
| Redis 7.4.12 Alpine | `sha256:e4ee3e03ce8f75471f40937a7c6b2b0e500390b6812fcdf5cb32c01295ded446` |

Bản Compose thử nghiệm trong guest dùng image phụ trợ mới hơn bản 16.2 và 7.2.4 trong archive. `docker compose config --quiet` và kiểm tra cấu hình kết xuất thành công. Dự kiến dùng mạng Docker nội bộ, API trên loopback guest, hai kho dữ liệu tạm riêng trong RAM, không publish DB/Redis và chỉ worker yêu cầu privileged. Đã tắt ghi log container trong bản thử vì script khởi động upstream in biến môi trường. Cần kiểm tra tương thích, quyền, ingress và egress trên cấu hình chạy thật. [Script server](https://github.com/judge0/judge0/blob/v1.13.1/scripts/server) · [Script worker](https://github.com/judge0/judge0/blob/v1.13.1/scripts/workers)

VirtualBox dùng NAT để tải image. Trước mỗi lượt chạy, cáp NAT được ngắt, các adapter 2–8 tắt và guest kiểm tra không còn default route IPv4/IPv6. Docker xác nhận mạng Compose có `internal=true`. Lượt đầu hết thời gian chờ khi gọi API qua loopback guest. Các lượt console tiếp theo bỏ publish cổng và gọi API trong network namespace của server bằng `nsenter`. Lượt host-only dùng proxy loopback guest nối vào namespace server qua Unix socket và tunnel SSH từ Windows. [Runbook](STATE_6_5_JUDGE0_SETUP.md)

### Host-only và quyền Worker

- Adapter duy nhất của VM được chuyển tạm sang host-only, cáp NAT ngắt, default route IPv4/IPv6 trống. Firewall guest chỉ cho máy quản trị trên subnet host-only đi vào SSH tạm ở cổng 2222 và nhận gói trả lời. Truy cập trực tiếp cổng API 2358 và SSH quản trị 22 bị chặn.
- SSH xác minh host key đã ghim. Listener tạm có một khóa được cấp cho client mô phỏng Worker và giới hạn đích tunnel đến `127.0.0.1:2358` của guest. Client không có khóa Worker không xác thực được. Token hợp lệ qua tunnel trả 200, thiếu hoặc sai token trả 401. Cả hai runtime trả Accepted qua tunnel và thao tác xóa bằng quyền Worker trả 403.
- Listener tổng hợp buộc vào adapter host-only của máy thử. Kết nối đối chứng tại máy thử thành công, còn fixture Python trong sandbox báo kết nối bị chặn. Yêu cầu bật network vẫn trả 422.
- Ngắt cáp và dừng lượt thử. Cleanup tự động đóng proxy và SSH tạm nhưng để lại bốn container khi phiên console nhận Ctrl+C. Đã dọn bốn container và đúng mạng thử nghiệm trước khi khôi phục NAT. Đã xác minh SSH quản trị hoạt động lại, không còn listener tạm và đã xóa khóa cùng token thử trên Windows.

## Runtime và sandbox

| Hạng mục | Kết quả | Còn phải xác minh bằng dữ liệu tổng hợp |
| --- | --- | --- |
| Python 3 | PASS | Runtime 71, Python 3.8.1, fixture Accepted. |
| C++17 | PASS | Runtime 54, GCC 9.2.0, `-std=c++17`, fixture `std::optional` Accepted. |
| C++20 | Ngoài MVP | Kết quả lịch sử. GCC 9.2.0 trả Compilation Error với `-std=c++20`, và thiếu `<span>` với `-std=c++2a`. |
| C++23 | Ngoài MVP | Kết quả lịch sử. GCC 9.2.0 trả Compilation Error và không nhận cờ dự thảo `-std=c++2b`. |
| Golden memory ceiling | PASS | Cả 8 bản ghi công khai khai báo `262144 KiB`, khớp `/config_info`. Fixture cấp phát 235 MiB chạy thành công. Fixture 270 MiB bị cgroup OOM ở mức `262144 KiB`. API trả NZEC, kernel journal xác nhận OOM. |
| CPU | PASS | Fixture bận CPU trả Time Limit Exceeded. Thời gian ghi nhận là 1,124 giây với giới hạn CPU 0,2 giây và phần thời gian bổ sung mặc định của Judge0. |
| Wall time | PASS | API từ chối mức dưới 1 giây với 422. Với wall limit 1 giây, fixture ngủ 4 giây trả Time Limit Exceeded ở 1,01 giây wall time và 0,013 giây CPU. |
| Memory, thread và file output | PASS | Fixture 32 MiB có OOM trong kernel và mức ghi nhận `32768 KiB`. Fixture thread dừng tạo thêm ở 2 thread với quota tổng 4 process/thread. Fixture ghi file nhận `EFBIG` với quota 64 KiB. Fixture stdout vượt quota trả NZEC, chưa có phân loại OLE riêng. |
| Filesystem | PASS | Fixture tạo và đọc marker tổng hợp trong thư mục làm việc. Fixture kế tiếp xác nhận marker không tồn tại. |
| Network | PASS | Đã xác minh listener đối chứng trong mạng Docker ở lượt console và listener đối chứng của Windows ở lượt host-only. Sandbox không kết nối được trong cả hai lượt. API từ chối `enable_network=true` với 422. |
| Xóa submission | PASS | Request ẩn danh trả 401. Xóa bằng quyền thường trả 403, quyền quản trị trả 200, truy vấn sau xóa trả 404. Cache submission tắt, log driver tắt và DB/Redis dùng kho tạm trong RAM trong lượt thử. |
| Orphan cleanup | PASS | Mô phỏng client mất token sau POST. Truy vấn quản trị tìm đúng fixture duy nhất, xóa và xác minh 404. |

Python 3.8.1 đã hết vòng đời hỗ trợ. GCC 9.2.0 và thư viện chuẩn giới hạn profile C++ ở C++17 cho MVP. Các image đã ghim giữ nguyên. Lớp mạng riêng và dữ liệu thử tổng hợp kiểm soát phạm vi kiểm thử. [Danh sách runtime upstream](https://github.com/judge0/judge0/blob/v1.13.1/db/languages/active.rb) · [Python release status](https://devguide.python.org/versions/)

Danh sách runtime upstream của Judge0 là dữ liệu nội bộ. API Practice chỉ công bố hai profile MVP. Worker của phase sau phải dùng allowlist riêng gồm ID 71 cho Python 3 và ID 54 với cờ cố định `-std=c++17` cho C++17.

Đối chiếu verdict thực tế. Judge0 trả status 5 cho TLE và status 6 cho CE. Fixture vượt bộ nhớ hoặc stdout có thể trả NZEC. Worker sau này phải giữ RE cho NZEC nếu thiếu bằng chứng đáng tin cậy cho lần chạy cụ thể. Quan sát của kernel trong lượt qualification và giá trị memory chạm trần riêng lẻ không đủ cho Worker suy ra MLE/OLE từ phản hồi API. [Judge0 API](https://ce.judge0.com/docs)

Các lượt thử dùng dữ liệu tổng hợp. Bốn lượt console và lượt host-only kết thúc với tài nguyên thử nghiệm được dọn. Ba image đã ghim được giữ trong cache riêng của guest. NAT được khôi phục sau khi dọn, với SSH chuyển tiếp qua Windows loopback như cấu hình ban đầu.

## Checkpoint tắt máy

- **Hoàn thành.** Phạm vi hai ngôn ngữ đã đồng bộ giữa seed, API và Workspace. Regression PostgreSQL và frontend đã được ghi ở trên. Qualification Judge0 qua mạng console-only và host-only đã có kết quả cho hai runtime MVP, cách ly, quota và cleanup.
- **Đang chờ tại checkpoint.** Review thay đổi local trên `feat/state-6-coding-workspace` và chạy lại Playwright live-stack. Việc tích hợp Worker thật và mã verdict thuộc phase sau khi được duyệt.
- **Đã lưu.** Script GRUB, bản Compose ghim digest, runner console-only, runner host-only, proxy, fixture và log đã lọc nằm tại `/home/judgeadmin/judge0-qualification/` trên VDI. Probe cho client Windows được lưu cùng thư mục với tên `worker-probe-windows.py`. Nếu lặp lại host-only, tạo khóa SSH và token thử mới cho phiên đó.
- **Trạng thái VM.** Console xác nhận danh sách container và mạng Compose thử nghiệm trống. VirtualBox xác nhận `dsa-judge0-ubuntu22` ở trạng thái `poweroff` sau ACPI shutdown. VDI, ba image ghim và cấu hình boot cgroup v1 sẵn sàng cho lần mở VM tiếp theo.
- **Khi tiếp tục.** Boot VM từ VDI và xác nhận lại SSH ở `127.0.0.1:12222`, Docker và cgroup v1. Review report và diff trước khi quyết định bắt đầu State 6.5.2.

## Xác nhận sau checkpoint

- VM đã boot từ VDI. SSH tại `127.0.0.1:12222` xác thực bằng host key đã ghim. Ubuntu 22.04.5 LTS và kernel `5.15.0-208-generic` đã được xác nhận trong guest.
- Dịch vụ SSH và Docker đều active. Docker Engine `29.10.2` và Compose `v5.8.1`. Boot dùng `systemd.unified_cgroup_hierarchy=0`, có các mount cgroup v1 cho CPU, memory và PID. Journal của lần boot hiện tại xác nhận Docker đã khởi tạo.
- Các digest trong bản Compose đã lưu và bằng chứng hai lượt qualification vẫn còn. Cổng `2222` và `2358` trong guest không có listener. Dùng lại kết quả runtime và sandbox đã đạt.
- Ca Playwright live-stack còn thiếu đã đạt trên stack riêng. **State 6.5.1 sẵn sàng để owner review. State 6.5.2 chờ duyệt.**
