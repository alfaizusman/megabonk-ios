// UIScene startup for iPhone Duo builds of Unity 2023.2.
//
// Apps built with the iOS 27 SDK must use the scene life cycle. Unity 2023.2
// predates that support, so this subclass holds back Unity's normal startup
// until UIKit has connected a window scene, then runs it unchanged. None of
// Unity's exported source files are edited.
#import <UIKit/UIKit.h>
#import "UnityAppController.h"

@interface UnityAppController (MegabonkInherited)
- (void)createUI;
@end

@interface MegabonkAppController : UnityAppController {
    NSDictionary *_megabonkLaunchOptions;
    UIWindowScene *_megabonkScene;
    BOOL _megabonkStarted;
}
- (void)megabonkEnterScene:(UIWindowScene *)scene;
@end

@interface MegabonkSceneDelegate : UIResponder <UIWindowSceneDelegate>
@end

@implementation MegabonkAppController

- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)launchOptions {
    // No window scene exists yet; MegabonkSceneDelegate continues from here.
    _megabonkLaunchOptions = [launchOptions copy];
    return YES;
}

- (void)megabonkEnterScene:(UIWindowScene *)scene {
    _megabonkScene = scene;
    if (_megabonkStarted) {
        // iOS may release a backgrounded scene and connect a new one later.
        if (self.window && self.window.windowScene != scene) {
            self.window.windowScene = scene;
            [self.window makeKeyAndVisible];
        }
        return;
    }
    _megabonkStarted = YES;
    UIApplication *application = UIApplication.sharedApplication;
    [super application:application didFinishLaunchingWithOptions:_megabonkLaunchOptions];
    _megabonkLaunchOptions = nil;

    // Templates that skip startup while the app state is "background" return
    // early above, because the state only changes after this callback. Their
    // initializer is safe to call twice.
    SEL initialize = NSSelectorFromString(@"initUnityWithApplication:");
    if ([self respondsToSelector:initialize]) {
        void (*start)(id, SEL, UIApplication *) = (void (*)(id, SEL, UIApplication *))[self methodForSelector:initialize];
        start(self, initialize, application);
    }
}

// Unity's own picker can miss a scene that is still being activated.
- (UIWindowScene *)pickStartupWindowScene:(NSSet<UIScene *> *)scenes {
    return _megabonkScene;
}

// Attach the window before it becomes visible, so the first game scene already
// sees the real screen size and safe area.
- (void)createUI {
    if (_megabonkScene && self.window.windowScene != _megabonkScene) self.window.windowScene = _megabonkScene;
    [super createUI];
}
@end

IMPL_APP_CONTROLLER_SUBCLASS(MegabonkAppController)

@implementation MegabonkSceneDelegate
- (MegabonkAppController *)controller {
    id<UIApplicationDelegate> delegate = UIApplication.sharedApplication.delegate;
    return [(id)delegate isKindOfClass:MegabonkAppController.class] ? (MegabonkAppController *)delegate : nil;
}
- (void)sceneWillEnterForeground:(UIScene *)scene {
    if (![scene isKindOfClass:UIWindowScene.class]) return;
    MegabonkAppController *controller = [self controller];
    if (!controller) { NSLog(@"[MegabonkDuo] Unexpected app delegate; Unity was not started."); return; }
    [controller megabonkEnterScene:(UIWindowScene *)scene];
    if ([controller respondsToSelector:@selector(applicationWillEnterForeground:)])
        [controller applicationWillEnterForeground:UIApplication.sharedApplication];
}
- (void)sceneDidBecomeActive:(UIScene *)scene {
    MegabonkAppController *controller = [self controller];
    if ([controller respondsToSelector:@selector(applicationDidBecomeActive:)])
        [controller applicationDidBecomeActive:UIApplication.sharedApplication];
}
- (void)sceneWillResignActive:(UIScene *)scene {
    MegabonkAppController *controller = [self controller];
    if ([controller respondsToSelector:@selector(applicationWillResignActive:)])
        [controller applicationWillResignActive:UIApplication.sharedApplication];
}
- (void)sceneDidEnterBackground:(UIScene *)scene {
    MegabonkAppController *controller = [self controller];
    if ([controller respondsToSelector:@selector(applicationDidEnterBackground:)])
        [controller applicationDidEnterBackground:UIApplication.sharedApplication];
}
@end

// Physical pixels of the live game view. Unity's Display.main.systemWidth keeps
// the size from launch, which is wrong after folding or unfolding.
extern "C" int MegabonkViewPixelSize(int *width, int *height) {
    if (!width || !height) return 0;
    UIView *view = (UIView *)GetAppController().unityView;
    CGSize size = view.bounds.size;
    CGFloat scale = view.contentScaleFactor;
    if (!(size.width > 0) || !(size.height > 0) || !(scale > 0)) return 0;
    *width = (int)lround(size.width * scale);
    *height = (int)lround(size.height * scale);
    return 1;
}
