#import <UIKit/UIKit.h>
#import <Foundation/Foundation.h>
#import <QuartzCore/QuartzCore.h>

@interface MegabonkSkinPicker : NSObject<UIDocumentPickerDelegate>
@property(nonatomic,strong) UIButton *button;
+ (instancetype)shared;
- (void)show:(BOOL)visible;
@end

@implementation MegabonkSkinPicker
+ (instancetype)shared {
    static MegabonkSkinPicker *instance = nil;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ instance = [[MegabonkSkinPicker alloc] init]; });
    return instance;
}
- (UIViewController *)root {
    for (UIScene *scene in UIApplication.sharedApplication.connectedScenes) {
        if (![scene isKindOfClass:UIWindowScene.class] ||
            scene.activationState != UISceneActivationStateForegroundActive) continue;
        for (UIWindow *w in ((UIWindowScene *)scene).windows)
            if (w.isKeyWindow && w.rootViewController) return w.rootViewController;
    }
    return nil;
}
- (UIViewController *)top {
    UIViewController *vc = [self root];
    while (vc.presentedViewController) vc = vc.presentedViewController;
    return vc;
}
- (void)show:(BOOL)visible {
    if (!visible) {
        [self.button removeFromSuperview];
        self.button = nil;
        return;
    }
    UIViewController *root = [self root];
    if (!root || self.button.superview) return;
    UIButton *b = [UIButton buttonWithType:UIButtonTypeSystem];
    [b setTitle:@"Skins" forState:UIControlStateNormal];
    [b setTitleColor:UIColor.whiteColor forState:UIControlStateNormal];
    b.backgroundColor = [UIColor colorWithRed:.10 green:.18 blue:.21 alpha:.9];
    b.layer.cornerRadius = 8;
    b.titleLabel.font = [UIFont boldSystemFontOfSize:16];
    b.translatesAutoresizingMaskIntoConstraints = NO;
    [b addTarget:self action:@selector(openMenu) forControlEvents:UIControlEventTouchUpInside];
    [root.view addSubview:b];
    UILayoutGuide *g = root.view.safeAreaLayoutGuide;
    [NSLayoutConstraint activateConstraints:@[
        [b.trailingAnchor constraintEqualToAnchor:g.trailingAnchor constant:-14],
        [b.bottomAnchor constraintEqualToAnchor:g.bottomAnchor constant:-24],
        [b.widthAnchor constraintGreaterThanOrEqualToConstant:92],
        [b.heightAnchor constraintEqualToConstant:44]
    ]];
    self.button = b;
}
- (NSURL *)modsFolder:(NSError **)error {
    NSURL *docs = [[NSFileManager defaultManager] URLsForDirectory:NSDocumentDirectory inDomains:NSUserDomainMask].firstObject;
    if (!docs) return nil;
    NSURL *mods = [docs URLByAppendingPathComponent:@"Mods" isDirectory:YES];
    if (![[NSFileManager defaultManager] createDirectoryAtURL:mods withIntermediateDirectories:YES attributes:nil error:error]) return nil;
    return mods;
}
- (void)message:(NSString *)message {
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(.35 * NSEC_PER_SEC)), dispatch_get_main_queue(), ^{
        UIViewController *vc = [self top];
        if (!vc || vc.isBeingDismissed) return;
        UIAlertController *alert = [UIAlertController alertControllerWithTitle:@"Skin mods" message:message preferredStyle:UIAlertControllerStyleAlert];
        [alert addAction:[UIAlertAction actionWithTitle:@"OK" style:UIAlertActionStyleDefault handler:nil]];
        [vc presentViewController:alert animated:YES completion:nil];
    });
}
- (void)openMenu {
    UIViewController *vc = [self top];
    if (!vc || vc.presentedViewController) return;
    UIAlertController *menu = [UIAlertController alertControllerWithTitle:@"Skin mods"
        message:@"Import a converted iOS skin ZIP. Restart the game to apply or disable a skin."
        preferredStyle:UIAlertControllerStyleActionSheet];
    [menu addAction:[UIAlertAction actionWithTitle:@"Import ZIP from Files" style:UIAlertActionStyleDefault handler:^(__unused UIAlertAction *a){
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(.25 * NSEC_PER_SEC)), dispatch_get_main_queue(), ^{
            UIViewController *host = [self top];
            if (!host || host.isBeingDismissed) return;
            UIDocumentPickerViewController *picker = [[UIDocumentPickerViewController alloc]
                initWithDocumentTypes:@[@"public.zip-archive"] inMode:UIDocumentPickerModeImport];
            picker.delegate = self;
            picker.allowsMultipleSelection = NO;
            [host presentViewController:picker animated:YES completion:nil];
        });
    }]];
    [menu addAction:[UIAlertAction actionWithTitle:@"Use original skin" style:UIAlertActionStyleDefault handler:^(__unused UIAlertAction *a){
        NSError *error = nil;
        NSURL *mods = [self modsFolder:&error];
        NSURL *active = [mods URLByAppendingPathComponent:@"active.txt"];
        BOOL ok = mods && [@"off" writeToURL:active atomically:YES encoding:NSUTF8StringEncoding error:&error];
        [self message:ok ? @"Custom skin disabled. Restart Megabonk." : @"Couldn't save skin selection."];
    }]];
    [menu addAction:[UIAlertAction actionWithTitle:@"Cancel" style:UIAlertActionStyleCancel handler:nil]];
    UIPopoverPresentationController *popover = menu.popoverPresentationController;
    if (popover) { popover.sourceView = self.button ?: vc.view; popover.sourceRect = popover.sourceView.bounds; }
    [vc presentViewController:menu animated:YES completion:nil];
}
- (void)documentPicker:(UIDocumentPickerViewController *)controller didPickDocumentsAtURLs:(NSArray<NSURL *> *)urls {
    NSURL *url = urls.firstObject;
    if (!url || ![url.pathExtension.lowercaseString isEqualToString:@"zip"]) {
        [self message:@"Choose a skin ZIP."]; return;
    }
    NSError *error = nil;
    BOOL scoped = [url startAccessingSecurityScopedResource];
    NSNumber *size = nil;
    BOOL readable = [url getResourceValue:&size forKey:NSURLFileSizeKey error:&error];
    if (!readable || !size || size.unsignedLongLongValue == 0 || size.unsignedLongLongValue > 64ULL * 1024 * 1024) {
        if (scoped) [url stopAccessingSecurityScopedResource];
        [self message:@"The ZIP is empty, inaccessible or too large."]; return;
    }
    NSURL *mods = [self modsFolder:&error];
    NSString *name = [NSString stringWithFormat:@"skin-%@.zip", NSUUID.UUID.UUIDString];
    NSURL *dest = [mods URLByAppendingPathComponent:name];
    BOOL copied = mods && [[NSFileManager defaultManager] copyItemAtURL:url toURL:dest error:&error];
    if (scoped) [url stopAccessingSecurityScopedResource];
    BOOL selected = copied && [name writeToURL:[mods URLByAppendingPathComponent:@"active.txt"] atomically:YES encoding:NSUTF8StringEncoding error:&error];
    if (!selected && copied) [[NSFileManager defaultManager] removeItemAtURL:dest error:NULL];
    [self message:selected ? @"Skin imported. Restart Megabonk to apply it." : @"Couldn't import the ZIP. The previous selection is unchanged."];
}
@end

extern "C" void MegabonkShowSkinPicker(int visible) {
    dispatch_async(dispatch_get_main_queue(), ^{ [[MegabonkSkinPicker shared] show:visible != 0]; });
}
