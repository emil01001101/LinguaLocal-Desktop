/* LinguaLocal.exe - starts LinguaLocal Desktop from its private Python runtime.
 *
 * Runs:  <runtime>\Scripts\pythonw.exe -I -m llwindow
 * The runtime is looked up next to this file first, then in %LOCALAPPDATA%\LinguaLocal4,
 * so a copy of the launcher placed elsewhere still works. Build: see launcher/build.sh.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

#define RUNTIME L"runtime50"
#define BUF 32768

static int exists(const wchar_t *path) {
    DWORD a = GetFileAttributesW(path);
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

/* Fills python and scripts with the runtime found in base, if any. */
static int find(const wchar_t *base, wchar_t *python, wchar_t *scripts) {
    if (!base || !*base) return 0;
    if (swprintf(scripts, BUF, L"%ls\\" RUNTIME L"\\Scripts", base) < 0) return 0;
    if (swprintf(python, BUF, L"%ls\\pythonw.exe", scripts) < 0) return 0;
    return exists(python);
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, PWSTR args, int show) {
    (void)inst; (void)prev; (void)args; (void)show;
    static wchar_t self[BUF], base[BUF], python[BUF], scripts[BUF], command[BUF], message[BUF];

    DWORD n = GetModuleFileNameW(NULL, self, BUF);
    int found = 0;
    if (n > 0 && n < BUF) {
        wcscpy(base, self);
        wchar_t *slash = wcsrchr(base, L'\\');
        if (slash) { *slash = 0; found = find(base, python, scripts); }
    }
    if (!found) {
        DWORD m = GetEnvironmentVariableW(L"LOCALAPPDATA", base, BUF - 32);
        if (m > 0 && m < BUF - 32) {
            wcscat(base, L"\\LinguaLocal4");
            found = find(base, python, scripts);
        }
    }
    if (!found) {
        MessageBoxW(NULL,
            L"LinguaLocal is not installed correctly.\n\n"
            L"Run Install.cmd again from the extracted LinguaLocal folder.",
            L"LinguaLocal", MB_OK | MB_ICONERROR);
        return 2;
    }

    /* -I: isolated mode, so the current folder and PYTHON* variables cannot inject code. */
    swprintf(command, BUF, L"\"%ls\" -I -m llwindow", python);
    STARTUPINFOW si; PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof si); si.cb = sizeof si;
    ZeroMemory(&pi, sizeof pi);
    if (!CreateProcessW(python, command, NULL, NULL, FALSE, 0, NULL, scripts, &si, &pi)) {
        swprintf(message, BUF, L"LinguaLocal could not start (error %lu).\n\n%ls\n\nRun Install.cmd again.",
                 GetLastError(), python);
        MessageBoxW(NULL, message, L"LinguaLocal", MB_OK | MB_ICONERROR);
        return 1;
    }
    /* Let the app take the foreground, then leave: the launcher does not stay running. */
    AllowSetForegroundWindow(pi.dwProcessId);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
