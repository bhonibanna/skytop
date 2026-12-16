// Private HWND capture. Only the approved editor rectangle leaves this DLL.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <roapi.h>
#include <dwmapi.h>
#include <d3d11.h>
#include <dxgi.h>
#include <windows.graphics.capture.interop.h>
#include <windows.graphics.directx.direct3d11.interop.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Graphics.Capture.h>
#include <winrt/Windows.Graphics.DirectX.Direct3D11.h>
#include <cstring>
#include <cstdint>

using namespace winrt;
using namespace winrt::Windows::Graphics::Capture;
using namespace winrt::Windows::Graphics::DirectX;
using namespace winrt::Windows::Graphics::DirectX::Direct3D11;

static RECT bounds(HWND window) {
    RECT r{};
    check_hresult(DwmGetWindowAttribute(window, DWMWA_EXTENDED_FRAME_BOUNDS, &r, sizeof r));
    return r;
}

static bool valid(HWND window, HWND editor, DWORD pid, RECT crop) {
    DWORD a{}, b{};
    RECT actual{};
    if ((window != editor && !IsChild(window, editor)) || GetForegroundWindow() != window ||
        !GetWindowThreadProcessId(window, &a) || !GetWindowThreadProcessId(editor, &b) ||
        a != pid || b != pid || !GetClientRect(editor, &actual)) return false;
    POINT origin{};
    if (!ClientToScreen(editor, &origin)) return false;
    OffsetRect(&actual, origin.x, origin.y);
    return EqualRect(&actual, &crop);
}

static HRESULT grab(HWND window, HWND editor, DWORD pid, RECT crop, BYTE* output, size_t bytes) {
    if (!output || !valid(window, editor, pid, crop)) return E_INVALIDARG;
    const RECT rect = bounds(window);
    const LONG w = crop.right - crop.left, h = crop.bottom - crop.top;
    if (w <= 0 || h <= 0 || uint64_t(w)*h > 20000000 || bytes != size_t(w)*h*4 ||
        crop.left < rect.left || crop.top < rect.top ||
        crop.right > rect.right || crop.bottom > rect.bottom) return E_INVALIDARG;
    if (!GraphicsCaptureSession::IsSupported()) return E_NOTIMPL;

    auto factory = get_activation_factory<GraphicsCaptureItem, IGraphicsCaptureItemInterop>();
    GraphicsCaptureItem item{nullptr};
    check_hresult(factory->CreateForWindow(window, guid_of<GraphicsCaptureItem>(), put_abi(item)));
    auto size = item.Size();
    if (size.Width != rect.right-rect.left || size.Height != rect.bottom-rect.top)
        return E_BOUNDS;

    // Reuse only the D3D device on the calling worker. Never retain frames,
    // capture items or a window session between samples.
    static thread_local com_ptr<ID3D11Device> device;
    if (!device || FAILED(device->GetDeviceRemovedReason())) {
        device = nullptr;
        check_hresult(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr,
            D3D11_CREATE_DEVICE_BGRA_SUPPORT, nullptr, 0, D3D11_SDK_VERSION,
            device.put(), nullptr, nullptr));
    }
    com_ptr<ID3D11DeviceContext> context;
    device->GetImmediateContext(context.put());
    com_ptr<::IInspectable> inspectable;
    check_hresult(CreateDirect3D11DeviceFromDXGIDevice(device.as<IDXGIDevice>().get(),
        inspectable.put()));
    auto pool = Direct3D11CaptureFramePool::CreateFreeThreaded(
        inspectable.as<IDirect3DDevice>(), DirectXPixelFormat::B8G8R8A8UIntNormalized, 2, size);
    auto session = pool.CreateCaptureSession(item);
    struct Cleanup {
        GraphicsCaptureSession& s;
        Direct3D11CaptureFramePool& p;
        ~Cleanup() noexcept {
            try { s.Close(); } catch (...) {}
            try { p.Close(); } catch (...) {}
        }
    } cleanup{session, pool};
    session.IsCursorCaptureEnabled(false);
    session.StartCapture();
    Direct3D11CaptureFrame frame{nullptr};
    for (int n = 0; n < 150 && !frame; ++n) {
        frame = pool.TryGetNextFrame();
        if (!frame) Sleep(8);
    }
    if (!frame) return HRESULT_FROM_WIN32(ERROR_TIMEOUT);
    if (frame.ContentSize().Width != size.Width || frame.ContentSize().Height != size.Height)
        return E_BOUNDS;
    auto access = frame.Surface().as<::Windows::Graphics::DirectX::Direct3D11::IDirect3DDxgiInterfaceAccess>();
    com_ptr<ID3D11Texture2D> src;
    check_hresult(access->GetInterface(__uuidof(ID3D11Texture2D), src.put_void()));
    D3D11_TEXTURE2D_DESC desc{};
    src->GetDesc(&desc);
    if (desc.Width != UINT(size.Width) || desc.Height != UINT(size.Height) ||
        desc.Format != DXGI_FORMAT_B8G8R8A8_UNORM) return E_BOUNDS;
    desc.Width = w;
    desc.Height = h;
    desc.Usage = D3D11_USAGE_STAGING;
    desc.BindFlags = desc.MiscFlags = 0;
    desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    com_ptr<ID3D11Texture2D> staging;
    check_hresult(device->CreateTexture2D(&desc, nullptr, staging.put()));
    D3D11_BOX box{UINT(crop.left-rect.left), UINT(crop.top-rect.top), 0,
                  UINT(crop.right-rect.left), UINT(crop.bottom-rect.top), 1};
    context->CopySubresourceRegion(staging.get(), 0, 0, 0, 0, src.get(), 0, &box);
    RECT after = bounds(window);
    if (!EqualRect(&rect, &after) || !valid(window, editor, pid, crop)) return E_ABORT;
    D3D11_MAPPED_SUBRESOURCE map{};
    check_hresult(context->Map(staging.get(), 0, D3D11_MAP_READ, 0, &map));
    for (LONG y = 0; y < h; ++y)
        std::memcpy(output + size_t(y)*w*4, static_cast<BYTE*>(map.pData) + size_t(y)*map.RowPitch, size_t(w)*4);
    context->Unmap(staging.get(), 0);
    return S_OK;
}

extern "C" __declspec(dllexport) HRESULT __stdcall SkytopCapture(
        HWND window, HWND editor, DWORD pid, const RECT* crop, BYTE* output, size_t bytes) noexcept {
    if (!window || !editor || !crop || !pid) return E_INVALIDARG;
    HRESULT init = RoInitialize(RO_INIT_SINGLETHREADED);
    if (FAILED(init)) return init;
    HRESULT hr;
    try { hr = grab(window, editor, pid, *crop, output, bytes); }
    catch (...) { hr = to_hresult(); }
    RoUninitialize();
    return hr;
}
