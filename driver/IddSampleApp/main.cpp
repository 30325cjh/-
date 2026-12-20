#include <iostream>
#include <vector>
#include <windows.h>
#include <swdevice.h>
#include <conio.h>

static const wchar_t* kStopEventName = L"Local\\PocketDisplay.IddSample.Stop";

struct CreationContext
{
    HANDLE eventHandle;
    HRESULT result;
};

VOID WINAPI CreationCallback(
    _In_ HSWDEVICE hSwDevice,
    _In_ HRESULT hrCreateResult,
    _In_opt_ PVOID pContext,
    _In_opt_ PCWSTR pszDeviceInstanceId)
{
    auto* context = static_cast<CreationContext*>(pContext);
    context->result = hrCreateResult;
    SetEvent(context->eventHandle);
    UNREFERENCED_PARAMETER(hSwDevice);
    UNREFERENCED_PARAMETER(pszDeviceInstanceId);
}

int __cdecl main(int argc, wchar_t* argv[])
{
    bool background = false;
    bool stopOnly = false;
    for (int i = 1; i < argc; ++i)
    {
        if (_wcsicmp(argv[i], L"--background") == 0) background = true;
        if (_wcsicmp(argv[i], L"--stop") == 0) stopOnly = true;
    }

    if (stopOnly)
    {
        HANDLE stopEvent = OpenEventW(EVENT_MODIFY_STATE, FALSE, kStopEventName);
        if (!stopEvent) return 0;
        SetEvent(stopEvent);
        CloseHandle(stopEvent);
        return 0;
    }

    HANDLE hEvent = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    if (!hEvent) return 2;
    HANDLE stopEvent = nullptr;
    if (background)
    {
        stopEvent = CreateEventW(nullptr, TRUE, FALSE, kStopEventName);
        if (!stopEvent || GetLastError() == ERROR_ALREADY_EXISTS)
        {
            if (stopEvent) CloseHandle(stopEvent);
            CloseHandle(hEvent);
            return 3;
        }
    }

    CreationContext context{ hEvent, E_PENDING };
    HSWDEVICE hSwDevice = nullptr;
    SW_DEVICE_CREATE_INFO createInfo = {};
    PCWSTR description = L"PocketDisplay Virtual Monitor";
    PCWSTR instanceId = L"IddSampleDriver";
    PCWSTR hardwareIds = L"IddSampleDriver\0\0";
    PCWSTR compatibleIds = L"IddSampleDriver\0\0";

    createInfo.cbSize = sizeof(createInfo);
    createInfo.pszzCompatibleIds = compatibleIds;
    createInfo.pszInstanceId = instanceId;
    createInfo.pszzHardwareIds = hardwareIds;
    createInfo.pszDeviceDescription = description;
    createInfo.CapabilityFlags = SWDeviceCapabilitiesRemovable |
        SWDeviceCapabilitiesSilentInstall |
        SWDeviceCapabilitiesDriverRequired;

    HRESULT hr = SwDeviceCreate(
        L"IddSampleDriver",
        L"HTREE\\ROOT\\0",
        &createInfo,
        0,
        nullptr,
        CreationCallback,
        &context,
        &hSwDevice);

    if (FAILED(hr))
    {
        if (stopEvent) CloseHandle(stopEvent);
        CloseHandle(hEvent);
        return 1;
    }

    DWORD waitResult = WaitForSingleObject(hEvent, 10000);
    if (waitResult != WAIT_OBJECT_0 || FAILED(context.result))
    {
        if (hSwDevice) SwDeviceClose(hSwDevice);
        if (stopEvent) CloseHandle(stopEvent);
        CloseHandle(hEvent);
        return 1;
    }

    if (background)
    {
        WaitForSingleObject(stopEvent, INFINITE);
    }
    else
    {
        wprintf(L"PocketDisplay virtual monitor is active. Press X to stop.\n");
        int key = 0;
        do { key = _getch(); } while (key != 'x' && key != 'X');
    }

    if (hSwDevice) SwDeviceClose(hSwDevice);
    if (stopEvent) CloseHandle(stopEvent);
    CloseHandle(hEvent);
    return 0;
}
