#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <winsock2.h>
#include <windows.h>
#include <bcrypt.h>
#include <array>
#include <algorithm>
#include <cstdint>
#include <cstring>

// UE4SS embeds Lua without exporting its C API. Native functions return
// existing arguments only. No Lua stack layout or engine addresses are used.
namespace {
using Byte = unsigned char;
constexpr int limit = 2048, header = 34, capacity = limit + header;
using Nonce = std::array<Byte, 16>;
using Tag = std::array<Byte, 32>;
struct Channel {
    SOCKET socket = INVALID_SOCKET;
    Nonce local{}, remote{};
    std::array<Byte, capacity> rx{}, tx{};
    int received{}, queued{}, sent{}, hello{};
    uint64_t reads{}, writes{};
    ULONGLONG activity{};
    bool connecting{}, fresh{};
    void close() {
        if (socket != INVALID_SOCKET) closesocket(socket);
        *this = {};
    }
    void start(SOCKET s, bool client) {
        socket = s;
        u_long mode = 1;
        if (ioctlsocket(s, FIONBIO, &mode) ||
            BCryptGenRandom(nullptr, local.data(), 16, BCRYPT_USE_SYSTEM_PREFERRED_RNG) != 0) {
            close();
            return;
        }
        connecting = client;
        fresh = true;
        activity = GetTickCount64();
        memcpy(tx.data(), local.data(), 16);
        queued = 16;
    }
    int length() const {
        return received < 2 ? 0 : (rx[0] << 8) | rx[1];
    }
    bool ready() const { return received >= header + length(); }
    bool flush() {
        if (sent == queued) return true;
        int n = send(socket, reinterpret_cast<const char*>(tx.data()) + sent, queued - sent, 0);
        if (n <= 0) return n < 0 && WSAGetLastError() == WSAEWOULDBLOCK;
        sent += n;
        return true;
    }
    bool poll() {
        if (GetTickCount64() - activity > 6000) return false;
        if (connecting) {
            WSAPOLLFD fd{socket, POLLWRNORM, 0};
            int n = WSAPoll(&fd, 1, 0);
            if (n <= 0) return n == 0;
            if (fd.revents & (POLLERR | POLLHUP | POLLNVAL)) return false;
            connecting = false;
        }
        if (!flush()) return false;
        if (ready()) return true;
        bool handshake = hello < 16;
        int& count = handshake ? hello : received;
        Byte* dst = handshake ? remote.data() : rx.data();
        int n = recv(socket, reinterpret_cast<char*>(dst + count), (handshake ? 16 : capacity) - count, 0);
        if (n <= 0) return n < 0 && WSAGetLastError() == WSAEWOULDBLOCK;
        count += n;
        if (handshake && hello == 16 && remote == local) return false;
        return received < 2 || (length() > 0 && length() <= limit);
    }
};
std::array<Channel, 8> peers;
Channel* current{};
SOCKET listener = INVALID_SOCKET;
BCRYPT_ALG_HANDLE algorithm{};
bool running{}, authority{};
std::array<Byte, limit + 32> input{};
int digits{}, cursor{};
sockaddr_in endpoint() {
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = htons(8211);
    return addr;
}
void stop() {
    if (!running) return;
    if (listener != INVALID_SOCKET) closesocket(listener);
    listener = INVALID_SOCKET;
    for (auto& peer : peers) peer.close();
    if (algorithm) BCryptCloseAlgorithmProvider(algorithm, 0);
    algorithm = nullptr;
    WSACleanup();
    running = false;
}
int open(bool server) {
    WSADATA data{};
    if (running || WSAStartup(MAKEWORD(2, 2), &data)) return 0;
    running = true;
    authority = server;
    if (BCryptOpenAlgorithmProvider(&algorithm, BCRYPT_SHA256_ALGORITHM, nullptr, BCRYPT_ALG_HANDLE_HMAC_FLAG)) {
        stop();
        return 0;
    }
    if (!server) return 1;
    auto addr = endpoint();
    listener = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    BOOL yes = TRUE;
    u_long mode = 1;
    if (listener == INVALID_SOCKET ||
        setsockopt(listener, SOL_SOCKET, SO_EXCLUSIVEADDRUSE, reinterpret_cast<char*>(&yes), sizeof yes) ||
        ioctlsocket(listener, FIONBIO, &mode) ||
        bind(listener, reinterpret_cast<sockaddr*>(&addr), sizeof addr) || listen(listener, 8)) {
        stop();
        return 0;
    }
    return 1;
}
bool sign(bool sending, Tag& mac, const Byte* body, int size) {
    std::array<Byte, limit + 40> buffer{};
    memcpy(buffer.data(), (sending ? current->local : current->remote).data(), 16);
    memcpy(buffer.data()+16, (sending ? current->remote : current->local).data(), 16);
    memcpy(buffer.data()+32, sending ? &current->writes : &current->reads, 8);
    memcpy(buffer.data()+40, body, size);
    auto result = BCryptHash(algorithm, input.data(), 32, buffer.data(), size+40, mac.data(), 32);
    SecureZeroMemory(input.data(), 32);
    return result == 0;
}
int selectPeer(int index) {
    current = &peers[index];
    cursor = digits = 0;
    return current->socket != INVALID_SOCKET && current->hello == 16 && current->sent >= 16;
}
int put(int digit) {
    if (digits >= static_cast<int>(input.size()) * 2) return 0;
    auto& byte = input[digits / 2];
    byte = static_cast<Byte>(digits % 2 ? byte | digit : digit << 4);
    ++digits;
    return 1;
}
}
#define API(name) extern "C" __declspec(dllexport) int su_##name(void*)
API(server) { return open(true); }
API(client) { return open(false); }
API(close) { stop(); return 0; }
API(poll) {
    if (!running) return 0;
    for (auto& peer : peers) {
        if (peer.socket != INVALID_SOCKET) {
            if (!peer.poll()) peer.close();
        } else if (authority) {
            auto s = accept(listener, nullptr, nullptr);
            if (s != INVALID_SOCKET) peer.start(s, false);
        } else {
            auto addr = endpoint();
            auto s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
            if (s != INVALID_SOCKET) {
                peer.start(s, true);
                if (peer.socket != INVALID_SOCKET && connect(s, reinterpret_cast<sockaddr*>(&addr), sizeof addr)
                    && WSAGetLastError() != WSAEWOULDBLOCK) peer.close();
            }
        }
        if (!authority) break;
    }
    return 0;
}
#define SLOT(n) API(slot##n) { return selectPeer(n); }
SLOT(0) SLOT(1) SLOT(2) SLOT(3) SLOT(4) SLOT(5) SLOT(6) SLOT(7)
#define DIGIT(n) API(put##n) { return put(n); }
DIGIT(0) DIGIT(1) DIGIT(2) DIGIT(3) DIGIT(4) DIGIT(5) DIGIT(6) DIGIT(7)
DIGIT(8) DIGIT(9) DIGIT(10) DIGIT(11) DIGIT(12) DIGIT(13) DIGIT(14) DIGIT(15)
API(fresh) { bool fresh = current->fresh; current->fresh = false; return fresh; }
API(drop) { current->close(); return 0; }
API(ready) { return current->ready(); }
API(send) {
    int size = digits / 2 - 32;
    if (size <= 0 || digits % 2 || current->sent != current->queued) return 0;
    Tag mac{};
    if (!sign(true, mac, input.data()+32, size)) return 0;
    auto& tx = current->tx;
    tx[0] = static_cast<Byte>(size >> 8);
    tx[1] = static_cast<Byte>(size);
    memcpy(tx.data()+2, mac.data(), 32);
    memcpy(tx.data()+header, input.data()+32, size);
    current->queued = header + size;
    current->sent = 0;
    ++current->writes;
    if (current->flush()) return 1;
    current->close();
    return 0;
}
API(verify) {
    Tag mac{};
    if (digits != 64 || !current->ready() ||
        !sign(false, mac, current->rx.data()+header, current->length())) return 0;
    unsigned diff = 0;
    for (int i=0; i<32; ++i) diff |= mac[i] ^ current->rx[2+i];
    return diff == 0;
}
API(read) {
    if (cursor >= current->length()*2) return 0;
    int byte = current->rx[header + cursor/2];
    return 1 + (cursor++ % 2 ? byte & 15 : byte >> 4);
}
API(consume) {
    int length = header + current->length();
    if (current->ready()) {
        current->received -= length;
        memmove(current->rx.data(), current->rx.data()+length, current->received);
        ++current->reads;
        current->activity = GetTickCount64();
    }
    return 0;
}
