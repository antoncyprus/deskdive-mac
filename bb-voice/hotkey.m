// Register four global shortcuts. No keyboard event tap or input monitoring.
#import <AppKit/AppKit.h>
#include <Carbon/Carbon.h>
#include <spawn.h>
#include <signal.h>
#include <sys/wait.h>
#include <string.h>

extern char **environ;
static char **command;
static pid_t child;
static pid_t live;

static OSStatus pressed(EventHandlerCallRef handler, EventRef event, void *ctx) {
    EventHotKeyID id;
    if (GetEventParameter(event, kEventParamDirectObject, typeEventHotKeyID,
                          NULL, sizeof(id), NULL, &id)) return eventNotHandledErr;
    if (id.id == 4) {
        if (live > 0 && waitpid(live, NULL, WNOHANG) == 0) {
            kill(live, SIGUSR1);
        } else {
            NSBeep();
        }
        return noErr;
    }
    if (id.id == 3) {
        if (live > 0 && waitpid(live, NULL, WNOHANG) == 0) return noErr;
        if ([NSRunningApplication runningApplicationsWithBundleIdentifier:@"local.bb-deskdive.voice"].count) {
            NSAlert *alert = [[NSAlert alloc] init];
            alert.messageText = @"Сначала выключи BB Voice (⌃⌥⌘V), затем нажми ⌃⌥⌘G.";
            [alert runModal];
            return noErr;
        }
        NSString *script = [NSHomeDirectory() stringByAppendingPathComponent:@".local/share/bb-deskdive/live.py"];
        char *args[] = {command[0], "-I", (char *)script.fileSystemRepresentation, NULL};
        // Ignore an early resume until the launcher has opened its private FIFO.
        signal(SIGUSR1, SIG_IGN);
        return posix_spawn(&live, args[0], NULL, NULL, args, environ);
    }
    if (id.id == 2) {
        if (live > 0 && waitpid(live, NULL, WNOHANG) == 0) {
            NSBeep();
            return noErr;
        }
        NSArray *apps = [NSRunningApplication runningApplicationsWithBundleIdentifier:@"local.bb-deskdive.voice"];
        if (apps.count) {
            for (NSRunningApplication *app in apps) [app terminate];
        } else {
            NSString *path = [NSHomeDirectory() stringByAppendingPathComponent:@"Applications/BB Voice.app"];
            [[NSWorkspace sharedWorkspace] openApplicationAtURL:[NSURL fileURLWithPath:path]
                configuration:[NSWorkspaceOpenConfiguration configuration] completionHandler:nil];
        }
        return noErr;
    }
    if (child > 0 && waitpid(child, NULL, WNOHANG) == 0) return noErr;
    return posix_spawn(&child, command[0], NULL, NULL, command, environ);
}

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    command = argv + 1;
    [NSApplication sharedApplication];
    [NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];
    EventTypeSpec type = {kEventClassKeyboard, kEventHotKeyPressed};
    if (InstallApplicationEventHandler(pressed, 1, &type, NULL, NULL)) return 3;
    EventHotKeyRef key;
    EventHotKeyID id = {0x4445534b, 1};
    OSStatus status = RegisterEventHotKey(kVK_ANSI_D, controlKey | optionKey | cmdKey,
                                          id, GetApplicationEventTarget(), 0, &key);
    id.id = 2;
    if (!status) status = RegisterEventHotKey(kVK_ANSI_V, controlKey | optionKey | cmdKey,
                                             id, GetApplicationEventTarget(), 0, &key);
    id.id = 3;
    if (!status) status = RegisterEventHotKey(kVK_ANSI_G, controlKey | optionKey | cmdKey,
                                             id, GetApplicationEventTarget(), 0, &key);
    id.id = 4;
    if (!status) status = RegisterEventHotKey(kVK_ANSI_R, controlKey | optionKey | cmdKey,
                                             id, GetApplicationEventTarget(), 0, &key);
    if (!strcmp(argv[1], "--probe")) return status ? 4 : 0;
    if (status) return 4;
    [NSApp run];
}
