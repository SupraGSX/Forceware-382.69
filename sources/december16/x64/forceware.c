/* XP AMD64 Setup selector. Original NVIDIA programs and profiles stay read-only. */
#define _WIN32_WINNT 0x0502
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#define TITLE L"Forceware 382.69 x64 (12-14-2026)"
static WCHAR folder[MAX_PATH], program[MAX_PATH], command[32768];

static BOOL framework(REGSAM view) {
    HKEY key;
    DWORD value = 0, type = 0, size = sizeof(value);
    if (RegOpenKeyExW(HKEY_LOCAL_MACHINE,
        L"SOFTWARE\\Microsoft\\NET Framework Setup\\NDP\\v4\\Full",
        0, KEY_QUERY_VALUE | view, &key) != ERROR_SUCCESS) return FALSE;
    LONG rc = RegQueryValueExW(key,L"Install",NULL,&type,(BYTE*)&value,&size);
    RegCloseKey(key);
    return rc == ERROR_SUCCESS && type == REG_DWORD && size == sizeof(value) && value == 1;
}

static BOOL codecs(UINT length) {
    const WCHAR leaf[] = L"\\windowscodecs.dll";
    if (!length || length + ARRAYSIZE(leaf) > MAX_PATH) return FALSE;
    lstrcatW(program,leaf);
    DWORD attr = GetFileAttributesW(program);
    return attr != INVALID_FILE_ATTRIBUTES && !(attr & FILE_ATTRIBUTE_DIRECTORY);
}

static BOOL offer_gfe(BOOL interactive) {
    OSVERSIONINFOEXW os = {0};
    os.dwOSVersionInfoSize = sizeof(os);
    if (!GetVersionExW((OSVERSIONINFOW*)&os) || os.dwMajorVersion != 5 ||
        os.dwMinorVersion != 2 || os.wProductType != VER_NT_WORKSTATION ||
        os.wServicePackMajor < 2) return FALSE;
    if (framework(KEY_WOW64_32KEY) || framework(KEY_WOW64_64KEY)) return TRUE;
    if (!interactive || !codecs(GetSystemWow64DirectoryW(program,MAX_PATH)) ||
        !codecs(GetSystemDirectoryW(program,MAX_PATH))) return FALSE;
    return MessageBoxW(NULL,
        L"Include GeForce Experience in NVIDIA Setup?\r\n\r\n"
        L"It requires Microsoft .NET Framework 4. Setup can try to download it. "
        L"The legacy download may be unavailable.\r\n\r\n"
        L"Choose No to install the drivers offline without GeForce Experience.",
        TITLE, MB_YESNO | MB_ICONQUESTION | MB_DEFBUTTON2) == IDYES;
}

static DWORD launch(void) {
    DWORD length = GetModuleFileNameW(NULL,folder,MAX_PATH);
    if (!length || length >= MAX_PATH) return ERROR_BAD_PATHNAME;
    while (length && folder[length-1] != L'\\') --length;
    if (!length || length + ARRAYSIZE(L"XPSetup.exe") > MAX_PATH) return ERROR_BAD_PATHNAME;
    folder[length] = 0;
    /* Skip the executable token and preserve the original argument tail. */
    const WCHAR *tail = GetCommandLineW();
    BOOL quoted = FALSE;
    while (*tail && (quoted || *tail > L' ')) {
        if (*tail == L'"') quoted = !quoted;
        ++tail;
    }
    while (*tail && *tail <= L' ') ++tail;
    const WCHAR *file = offer_gfe(!*tail) ? L"XPSetup.exe" : L"setup.exe";
    lstrcpyW(program,folder);
    lstrcatW(program,file);
    if (lstrlenW(program) + lstrlenW(tail) + 4 > (int)ARRAYSIZE(command))
        return ERROR_FILENAME_EXCED_RANGE;
    lstrcpyW(command,L"\"");
    lstrcatW(command,program);
    lstrcatW(command,*tail ? L"\" " : L"\"");
    lstrcatW(command,tail);
    STARTUPINFOW si = {0};
    PROCESS_INFORMATION pi;
    si.cb = sizeof(si);
    if (!CreateProcessW(program,command,NULL,NULL,FALSE,0,NULL,folder,&si,&pi))
        return GetLastError();
    CloseHandle(pi.hThread);
    DWORD code;
    if (WaitForSingleObject(pi.hProcess,INFINITE) != WAIT_OBJECT_0 ||
        !GetExitCodeProcess(pi.hProcess,&code)) code = GetLastError();
    CloseHandle(pi.hProcess);
    return code;
}

void WINAPI start(void) {
    ExitProcess(launch());
}
