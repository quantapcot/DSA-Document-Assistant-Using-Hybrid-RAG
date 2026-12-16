#!/bin/bash
set -euo pipefail
umask 077
test "$(hostname)" = dsa-judge0-ubuntu22
test "$(docker info --format '{{.CgroupVersion}}')" = 1
stale_judge0=$(docker ps -aq --filter label=com.docker.compose.project=dsa-judge0-qualification)
if [[ -n $stale_judge0 ]]; then
    echo 'Removing stale dsa-judge0-qualification containers from previous run'
    docker rm -f $stale_judge0 >/dev/null
fi
docker network rm dsa-judge0-qualification_default >/dev/null 2>&1 || true
test -z "$(docker ps -aq)"
docker image ls --digests --format "{{.Repository}} {{.Digest}}"
cd /etc/dsa-judge0-local
test -d /run/systemd/system
test "$(stat -c %u:%a credentials)" = "0:600"
test ! -e /run/dsa-judge0-local.ready
mapfile -t credential < credentials
test "${#credential[@]}" = 3
[[ ${credential[0]} =~ ^ssh-ed25519\ [[:alnum:]/+=]+\ dsa-worker-qualification$ ]]
[[ ${credential[1]} =~ ^[0-9a-f]{64}$ ]]
[[ ${credential[2]} =~ ^[0-9a-f]{64}$ ]]
export JUDGE_AUTH="${credential[1]}"
export JUDGE_ADMIN="${credential[2]}"
if [[ ${DSA_JUDGE0_EPHEMERAL_CREDENTIALS:-0} == 1 ]]; then rm -- credentials; fi
for name in RAILS_SECRET REDIS_SECRET DB_SECRET; do export "$name=$(openssl rand -hex 64)"; done

stage=$(mktemp -d /run/dsa-hostonly-XXXXXXXX)
chmod 0755 "$stage"
printf 'restrict,port-forwarding,permitopen="127.0.0.1:2358" %s\n' "${credential[0]}" > "$stage/authorized_keys"
chmod 0644 "$stage/authorized_keys"
unset credential
install -m 0600 qualification.compose.yaml tunnel-proxy.py "$stage/"
cd "$stage"
compose() { docker compose -f qualification.compose.yaml "$@"; }
iface=enp0s3
guest=192.168.56.247
peer=192.168.56.1
cleanup() {
    status=$?
    trap - EXIT
    rm -f -- /run/dsa-judge0-local.ready
    for proc in "${ssh_pid:-}" "${tcp_pid:-}" "${unix_pid:-}"; do
        if [[ -n $proc ]]; then kill "$proc" 2>/dev/null || true; fi
    done
    if [[ ${started:-0} = 1 ]]; then compose down --timeout 10 --remove-orphans || status=1; fi
    if [[ ${net_changed:-0} = 1 ]]; then
        iptables -D INPUT -i "$iface" -j DSA651_IN || true
        iptables -D OUTPUT -o "$iface" -j DSA651_OUT || true
        iptables -F DSA651_IN && iptables -X DSA651_IN || true
        iptables -F DSA651_OUT && iptables -X DSA651_OUT || true
        ip6tables -D INPUT -i "$iface" -j DROP || true
        ip6tables -D OUTPUT -o "$iface" -j DROP || true
        ip -4 addr del "$guest/24" dev "$iface" || true
        if [[ "$(systemctl is-system-running 2>/dev/null || true)" != "stopping" ]]; then
            systemctl start systemd-networkd.socket systemd-networkd.service || status=1
        fi
    fi
    rm -f -- "$stage/authorized_keys" "$stage/judge.sock" "$stage/sshd.conf" "$stage/tunnel-proxy.py" "$stage/qualification.compose.yaml"
    rmdir "$stage" || true
    if [[ -z "$(docker ps -aq --filter label=com.docker.compose.project=dsa-judge0-qualification)" ]]; then echo 'Qualification containers removed'; else status=1; fi
    echo "HOSTONLY_DONE=$status"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 0' INT TERM
compose config --quiet
touch /run/dsa-judge0-local.ready
chmod 0644 /run/dsa-judge0-local.ready
echo 'HOSTONLY_READY_FOR_SWITCH'
for i in {1..150}; do
    carrier=$(cat "/sys/class/net/$iface/carrier" 2>/dev/null || true)
    if [[ $carrier = 0 ]]; then break; fi
    sleep 2
done
test "$carrier" = 0
iptables -N DSA651_IN
iptables -N DSA651_OUT
net_changed=1
iptables -A DSA651_IN -s "$peer" -d "$guest" -p tcp --dport 2222 -m conntrack --ctstate NEW,ESTABLISHED -j ACCEPT
iptables -A DSA651_IN -j DROP
iptables -A DSA651_OUT -s "$guest" -d "$peer" -p tcp --sport 2222 -m conntrack --ctstate ESTABLISHED -j ACCEPT
iptables -A DSA651_OUT -j DROP
iptables -I INPUT -i "$iface" -j DSA651_IN
iptables -I OUTPUT -o "$iface" -j DSA651_OUT
ip6tables -I INPUT -i "$iface" -j DROP
ip6tables -I OUTPUT -o "$iface" -j DROP
systemctl stop systemd-networkd.socket systemd-networkd.service
ip -4 addr flush dev "$iface"
ip -6 addr flush dev "$iface"
ip -4 route flush dev "$iface"
ip -6 route flush dev "$iface"
ip link set "$iface" up
ip -4 address add "$guest/24" dev "$iface"
test -z "$(ip -4 route show default)"
test -z "$(ip -6 route show default)"
rm -f -- /run/dsa-judge0-local.ready
echo 'HOSTONLY_GUEST_ISOLATION_ACTIVE'
started=1
compose up -d --pull never
test "$(docker network inspect dsa-judge0-qualification_default --format '{{.Internal}}')" = true
echo 'Docker network internal=true'
server=$(compose ps -q server)
server_pid=$(docker inspect --format '{{.State.Pid}}' "$server")
test "$server_pid" -gt 0
nsenter --target "$server_pid" --net -- python3 tunnel-proxy.py unix &
unix_pid=$!
for i in {1..20}; do test ! -S judge.sock || break; sleep 1; done
test -S judge.sock
python3 tunnel-proxy.py tcp &
tcp_pid=$!
cat > sshd.conf <<CFG
Port 2222
ListenAddress $guest
HostKey /etc/ssh/ssh_host_ed25519_key
AuthorizedKeysFile $stage/authorized_keys
AllowUsers judgeadmin
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
AllowTcpForwarding local
PermitOpen 127.0.0.1:2358
AllowStreamLocalForwarding no
AllowAgentForwarding no
X11Forwarding no
PermitTTY no
MaxSessions 0
UsePAM no
CFG
/usr/sbin/sshd -t -f "$stage/sshd.conf"
/usr/sbin/sshd -D -e -f "$stage/sshd.conf" &
ssh_pid=$!
echo 'HOSTONLY_TEST_WINDOW_OPEN'
wait "$ssh_pid"

