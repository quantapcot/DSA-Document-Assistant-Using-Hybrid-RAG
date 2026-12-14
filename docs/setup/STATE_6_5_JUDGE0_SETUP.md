# State 6.5.1 — Chuẩn bị Ubuntu VM cho Judge0

MVP chỉ cung cấp Python 3 và C++17 trên Judge0 CE 1.13.1. Ubuntu VM và cgroup v1 đã hoạt động. Xem [báo cáo qualification](STATE_6_5_1_IMPLEMENTATION_REPORT.md) để đối chiếu các kết quả thực tế và điều kiện còn thiếu. Phần kiểm tra Windows bên dưới ghi lại thời điểm trước khi dựng VM.

## 1. Kết quả audit máy Windows

| Hạng mục | Kết quả kiểm tra |
| --- | --- |
| Hệ điều hành | Windows 11 Home Single Language 64-bit, build 26300 |
| CPU | AMD Ryzen AI 7 350, 8 nhân và 16 luồng |
| RAM | 31,1 GiB khả dụng cho hệ điều hành, còn trống khoảng 8,2 GiB tại thời điểm đo |
| Đĩa | C: trống 109,3 GiB. D: trống 270,4 GiB |
| Virtualization | Firmware báo đã bật virtualization và Windows báo có hypervisor đang chạy |
| Windows features | Virtual Machine Platform và WSL đã bật. Windows Hypervisor Platform (`HypervisorPlatform`) đang tắt |
| Môi trường hiện tại | Thấy Ubuntu WSL2 và Docker Desktop WSL2. Không thấy Hyper-V Manager/VM cmdlets, VirtualBox hay VMware Workstation ở đường dẫn đã kiểm tra |

Các bit VM Monitor/SLAT trả về false trong truy vấn WMI khi hypervisor đang chạy. Kết quả WMI này không đủ để kết luận CPU không hỗ trợ virtualization. Windows Home không cung cấp vai trò Hyper-V đầy đủ để dùng Hyper-V Manager tạo VM. [Tài liệu Microsoft về Hyper-V](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/get-started/Install-Hyper-V)

### Phương án đề xuất

Dùng **Oracle VirtualBox 7.2 x64 có điều kiện** trên máy này. Ổ D: đủ chỗ cho ổ đĩa ảo cấp phát động 50 GiB. Bắt đầu với **4 vCPU, 4 GiB RAM** để cài Ubuntu. Trước qualification, đóng ứng dụng nặng để Windows có khoảng 10 GiB RAM trống, rồi cấp **6 GiB RAM** cho VM. Giữ tối đa hai job Judge0 chạy đồng thời khi kiểm thử.

Oracle yêu cầu **Windows Hypervisor Platform** cho đường chạy VirtualBox cùng hypervisor đang hoạt động. Chỉ dùng phương án này nếu bạn đồng ý cài VirtualBox và tự bật đúng tính năng WHP khi cần. Nếu máy yêu cầu thay đổi BIOS, tắt Hyper-V/WSL, tắt tính năng bảo mật host, hoặc VirtualBox chạy không ổn với hypervisor hiện hữu, hãy dừng và dùng một VM Ubuntu riêng do owner cung cấp trên máy khác. Ubuntu đang có trong WSL không đáp ứng yêu cầu VM tách biệt ở State này. [Oracle về chạy VirtualBox cùng Hyper-V](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/AdvancedTopics.html)

## 2. Tải và tạo VM trên Windows

1. Tải bộ cài **VirtualBox cho Windows hosts** từ Oracle. Không cần Extension Pack. Nếu bạn chọn phương án local và đồng ý thay đổi WHP, mở **Turn Windows features on or off**, bật riêng **Windows Hypervisor Platform** và khởi động lại nếu Windows yêu cầu. Giữ các tùy chọn WSL, Virtual Machine Platform, Docker Desktop và bảo mật khác hiện có.
2. Tải **Ubuntu Server 22.04.5 LTS AMD64** và file `SHA256SUMS` cùng trang release. Dùng ISO `ubuntu-22.04.5-live-server-amd64.iso`. [VirtualBox Windows hosts](https://www.virtualbox.org/wiki/Downloads) · [Ubuntu Server 22.04.5](https://releases.ubuntu.com/22.04.5/) · [SHA256SUMS của Ubuntu](https://releases.ubuntu.com/22.04.5/SHA256SUMS)
3. Trong PowerShell ở thư mục tải xuống, kiểm tra chữ ký bộ cài và checksum ISO. Dừng nếu chữ ký không hợp lệ hoặc hash sai.

   ```powershell
   $installer = @(Get-ChildItem -File -Filter 'VirtualBox-*-Win.exe')
   if ($installer.Count -ne 1) { throw 'Keep one VirtualBox installer in this folder' }
   $signature = Get-AuthenticodeSignature -LiteralPath $installer[0].FullName
   $signature | Select-Object Path, Status, @{Name='Signer'; Expression={$_.SignerCertificate.Subject}}
   if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Oracle') {
       throw 'VirtualBox installer signature is invalid or unexpected'
   }

   $iso = 'ubuntu-22.04.5-live-server-amd64.iso'
   $line = Get-Content -LiteralPath '.\SHA256SUMS' |
       Where-Object { $_ -match ("\*" + [regex]::Escape($iso) + '$') }
   $expected = ($line -split '\s+')[0]
   $actual = (Get-FileHash -LiteralPath $iso -Algorithm SHA256).Hash
   if (-not $expected -or $actual -ine $expected) { throw 'Ubuntu ISO SHA-256 mismatch' }
   'Ubuntu ISO checksum OK'
   ```

4. Cài VirtualBox bằng bộ cài đã xác minh. Trong VirtualBox Manager, chọn **New**. Đặt tên `dsa-judge0-ubuntu22`, thư mục máy `D:\VMs`, chọn ISO Ubuntu Server, chọn Ubuntu 64-bit và bỏ cài đặt unattended. Cấp CPU/RAM như trên. Tạo VDI cấp phát động 50 GiB. Giữ mặc định cho firmware của VM và để nested virtualization tắt.
5. Trong **Settings**, tắt Shared Clipboard và Drag and Drop, giữ Shared Folders trống. Dùng **NAT** tạm thời cho adapter 1 để cài guest và tải gói. Giữ danh sách Port Forwarding trống, tránh bridged networking. Chưa chạy sandbox trong giai đoạn này.
6. Boot từ ISO, chọn cài Ubuntu Server lên **VDI mới 50 GiB** và tạo một tài khoản quản trị riêng trong guest. Có thể chọn OpenSSH Server để dùng ở bước mạng riêng sau này. Không mount hay pass-through ổ Windows, thư mục repo hoặc socket Docker của host. Sau khi boot vào VDI, kiểm tra OS và tài nguyên từ console.

   ```bash
   cat /etc/os-release
   uname -m
   uname -r
   nproc
   free -h
   lsblk
   stat -fc %T /sys/fs/cgroup
   findmnt -t cgroup,cgroup2
   ```

Mong đợi Ubuntu 22.04 và `x86_64`. Upstream Judge0 CE `v1.13.1` mô tả thiết lập legacy cgroup trên Ubuntu 22.04. Nếu guest dùng `cgroup2fs`, ghi lại output và dừng trước khi khởi động Judge0. Owner cần cung cấp VM tương thích hoặc duyệt riêng phương án cho **guest**. Không thay đổi GRUB trong lượt này. [Yêu cầu của release Judge0](https://github.com/judge0/judge0/releases/tag/v1.13.1)

## 3. Chuẩn bị Docker Engine bên trong guest

Chạy lệnh sau trong **Ubuntu VM**, lúc guest còn NAT để tải gói. Docker Desktop trên Windows giữ nguyên. Dùng console VM, hoặc SSH riêng nếu đã cấu hình đường quản trị. Cập nhật các gói guest trước qualification.

```bash
sudo apt-get update
sudo apt-get upgrade
sudo apt-get install ca-certificates curl jq unzip
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
printf 'deb [arch=%s signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu jammy stable\n' \
  "$(dpkg --print-architecture)" | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt-get update
sudo apt-get install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl is-active docker
sudo docker version --format '{{.Server.Version}}'
sudo docker compose version
sudo docker info --format 'cgroup={{.CgroupVersion}} driver={{.CgroupDriver}}'
```

Giữ phiên bản Docker Engine và Compose vừa kiểm tra trong ghi chú qualification. Nếu runtime Judge0 báo không tương thích với Docker/cgroup, dừng tại blocker. Không hạ phiên bản hoặc nới sandbox để thử qua. [Docker Engine trên Ubuntu](https://docs.docker.com/engine/install/ubuntu/)

## 4. Chuẩn bị artifact Judge0 và mạng riêng

Tại thời điểm audit, GitHub Releases báo **Judge0 CE `v1.13.1`**. Upstream ghi nhận bản này vá CVE-2024-28185, CVE-2024-28189 và CVE-2024-29021. Docker Hub registry trả manifest v2, xác nhận `linux/amd64` và digest dưới đây. Đây là bằng chứng provenance từ registry, chưa phải kết quả chạy image. [Official release](https://github.com/judge0/judge0/releases/tag/v1.13.1) · [Security advisories](https://github.com/judge0/judge0/security/advisories) · [Docker Hub](https://hub.docker.com/r/judge0/judge0/tags)

Sau khi kiểm tra lại release/advisories và cgroup phù hợp, có thể tải trước artifact vào VM. Đoạn lệnh sau chỉ tải archive và image vào **guest**, chưa chạy service.

```bash
mkdir -p "$HOME/judge0-qualification"
cd "$HOME/judge0-qualification"
curl --fail --show-error --location --output judge0-v1.13.1.zip \
  https://github.com/judge0/judge0/releases/download/v1.13.1/judge0-v1.13.1.zip
unzip -l judge0-v1.13.1.zip
image='judge0/judge0@sha256:6b5d6a66aa19a8e878a52ea3c6a560afc1086734d96e2885b561fd5c6018f082'
sudo docker pull --platform linux/amd64 "$image"
sudo docker image inspect --format '{{.Os}}/{{.Architecture}} {{join .RepoDigests " "}}' "$image"
```

Trước khi owner duyệt cấu hình chạy, kiểm tra các image phụ trợ PostgreSQL/Redis của release, chọn bản vá tương thích và pin digest trong cấu hình **riêng của guest**. Compose nguồn của tag còn khai báo `latest`, publish cổng 2358 và cấp container privilege. Chốt cả hai service Judge0 bằng image đã pin, bind API vào `127.0.0.1` của guest và giữ DB/Redis nội bộ. Chỉ dùng các privilege upstream cần thiết trong VM chuyên dụng. [Compose của tag](https://github.com/judge0/judge0/blob/v1.13.1/docker-compose.yml)

- Console-only là chế độ đầu tiên. Khi gói và image đã có, ngắt adapter NAT trước khi chạy fixture. Giữ VM tách khỏi DB ứng dụng, tài liệu người dùng và secrets.
- Khi cần kiểm tra kết nối từ Worker, dùng một adapter **host-only** riêng, không default gateway, không NAT/bridge. Kiểm tra IP bằng `ip -br address` và `ip route` trong guest. Cho quản trị viên và Worker dùng SSH tunnel đến API loopback của guest. Dùng SSH key riêng của môi trường test và xác minh fingerprint từ console. Cổng local dưới đây là ví dụ.

```powershell
$guest = Read-Host 'IPv4 host-only của VM'
$guestUser = Read-Host 'Tên tài khoản SSH của VM'
Test-NetConnection -ComputerName $guest -Port 22
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:12358:127.0.0.1:2358 "${guestUser}@${guest}"
```

- Trước khi chạy fixture, giới hạn ingress đến quản trị/Worker, chặn guest và sandbox truy cập mạng ứng dụng, Internet và các dịch vụ host ngoài đường quản trị cần thiết. Guest firewall và policy của Docker cần được xác nhận riêng. Việc rút NAT chỉ kiểm tra được topology console. Lặp lại thử nghiệm network trên topology host-only để chứng minh chính sandbox bị chặn trong khi đường quản trị hợp lệ vẫn hoạt động.
- Lượt host-only đã nghiệm thu dùng SSH riêng cho client mô phỏng Worker với khóa riêng, host key ghim, local forwarding duy nhất đến `127.0.0.1:2358` trong guest và không cấp shell. Nếu mạng Docker nội bộ bỏ publish cổng, proxy chỉ bind loopback của guest và dùng Unix socket để nối đến loopback trong namespace của server. Firewall guest chỉ chấp nhận cổng SSH dành cho Worker từ IP host-only được phép. Kiểm tra 200 cho token đúng, 401 cho token thiếu/sai, không truy cập trực tiếp được API và fixture sandbox không kết nối được tới listener tổng hợp trên host.
- Cấu hình Judge0 cho đợt qualification gồm auth header bắt buộc, quyền delete riêng, `COUNT=2`, network mặc định tắt và không cho request bật, telemetry tắt, `wait`, callback, command-line args, additional files và batch tắt. Chỉ cho compiler options do Worker kiểm soát cho profile C++ đã qualified. Không lưu keys vào repo hay đặt token trong URL. [Judge0 configuration của tag](https://github.com/judge0/judge0/blob/v1.13.1/judge0.conf) · [Judge0 API](https://ce.judge0.com/docs)

## 5. Ma trận qualification sau khi VM sẵn sàng

Chỉ dùng chương trình ngắn, dữ liệu tổng hợp và quota an toàn. Lưu **chỉ kết quả đã lọc** như versions, digests, giới hạn, verdict và trạng thái cleanup. Không dùng private Golden bundle, reference solutions hay credentials dự án trong đợt này.

| Kiểm tra | Điều kiện PASS |
| --- | --- |
| Release, image và guest | Releases/advisories được đối chiếu lại. Digest trực tiếp khớp image đang chạy. OS, kernel, Docker, cgroup và cấu hình private đã được ghi nhận. |
| Python 3 và C++17 | Xác minh Python 3.8.1 ở ID 71 và GCC 9.2.0 ở ID 54 qua runtime thực tế. Chạy fixture Python và biên dịch fixture C++ với `-std=c++17`. Python 3.8 đã hết vòng đời hỗ trợ. [Python release status](https://devguide.python.org/versions/) |
| Golden memory ceiling | Cả 8 problem hiện khai báo `262144 KiB`. Tại instance thật, kiểm tra `max_memory_limit` trong `/config_info`, kiểm tra đơn vị với image đang chạy và gửi submission synthetic có giới hạn tương đương 256 MiB. Request phải được chấp nhận và đúng giới hạn phải được thực thi. Không giảm giới hạn Golden để vượt qualification. |
| CPU, wall time, memory, process/thread và output | Fixture giới hạn chứng minh runtime dừng đúng quota, có bằng chứng phân biệt TLE, MLE, OLE hoặc lỗi tài nguyên chưa xác định. Một lần `RE` hoặc một số đo memory riêng lẻ không chứng minh MLE. |
| Verdict của Worker | Ánh xạ `NZEC` thành `RE` khi thiếu bằng chứng đáng tin cậy cho chính lần chạy. Số đo chạm ngưỡng và stdout trống không đủ để phân loại MLE hoặc OLE. |
| Filesystem và network | Sandbox chỉ thấy vùng đã cho phép, dữ liệu giữa hai lượt chạy tách biệt. Sandbox không truy cập được đích test tổng hợp trong topology dự kiến, trong khi client quản trị được phép vẫn truy cập được đường kiểm thử. Không thử vượt sandbox hoặc đụng dữ liệu host thật. |
| Submission deletion | Request xóa có quyền thực hiện được, sau đó đọc lại trả về không tìm thấy. Kiểm tra bằng fixture tổng hợp và xác nhận chính sách log/backup của instance không giữ nội dung thử ngoài thời gian cho phép. |
| Orphan cleanup | Tạo tình huống client kiểm thử mất token sau một lần submit hợp lệ. Dùng quy trình quản trị đã duyệt để xác minh và dọn fixture mồ côi, không gửi lại source. Dừng và ghi blocker nếu không có cơ chế đối soát hoặc dọn an toàn. |

**Memory preflight.** Ví dụ `/config_info` trong tài liệu upstream hiện hiển thị `256000`, thấp hơn `262144`. File cấu hình nguồn của tag mô tả mặc định tối đa khác. Dùng giá trị của instance đang chạy để xác minh. Nếu cap hiệu lực thấp hơn mức Golden, đánh dấu **BLOCKED** và báo lại để owner duyệt cấu hình Judge0 trên VM riêng. [Tài liệu `/config_info`](https://ce.judge0.com/docs) · [Cấu hình memory của tag](https://github.com/judge0/judge0/blob/v1.13.1/judge0.conf)

## Bàn giao VM

Gửi lại phiên bản Ubuntu/kernel, cgroup, Docker/Compose, lượng CPU/RAM đã cấp và xác nhận VM đã tách khỏi ứng dụng. Nếu chưa đạt cgroup hoặc WHP, gửi trạng thái lỗi đã che các dữ liệu nhạy cảm. Chuyển thông tin truy cập qua kênh riêng. Tiếp tục qualification sau khi VM được xác nhận. **State 6.5.2 vẫn chưa bắt đầu.**
