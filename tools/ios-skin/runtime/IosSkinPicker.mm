#import <UIKit/UIKit.h>
#import <Foundation/Foundation.h>
#import <QuartzCore/QuartzCore.h>

static int skinSelectionGeneration = 0;

@interface MegabonkSkinPicker : NSObject<UIDocumentPickerDelegate>
@property(nonatomic,strong) UIButton *button;
@property(nonatomic,strong) UIView *overlay;
@property(nonatomic,strong) UILabel *statusLabel;
@property(nonatomic,assign) BOOL played;
+ (instancetype)shared;
- (void)show:(BOOL)visible;
- (void)updateStatus;
- (void)openMenu;
- (NSURL *)modsFolder:(NSError **)error;
- (BOOL)selectName:(NSString *)name folder:(NSURL *)mods;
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
- (UIButton *)launcherButton:(NSString *)title color:(UIColor *)color action:(SEL)action {
    UIButton *b = [UIButton buttonWithType:UIButtonTypeSystem];
    [b setTitle:title forState:UIControlStateNormal];
    [b setTitleColor:UIColor.whiteColor forState:UIControlStateNormal];
    b.titleLabel.font = [UIFont boldSystemFontOfSize:19];
    b.backgroundColor = color;
    b.layer.cornerRadius = 10;
    [b.heightAnchor constraintEqualToConstant:52].active = YES;
    [b addTarget:self action:action forControlEvents:UIControlEventTouchUpInside];
    return b;
}
- (void)closeLauncher {
    self.played = YES;
    [self show:NO];
}
- (void)show:(BOOL)visible {
    if (!visible) {
        [self.overlay removeFromSuperview];
        self.overlay = nil;
        self.statusLabel = nil;
        self.button = nil;
        return;
    }
    UIViewController *root = [self root];
    if (self.played || !root || self.overlay.superview) return;
    UIView *cover = [[UIView alloc] initWithFrame:CGRectZero];
    cover.translatesAutoresizingMaskIntoConstraints = NO;
    cover.backgroundColor = [UIColor colorWithRed:.055 green:.09 blue:.105 alpha:1];
    cover.userInteractionEnabled = YES;
    [root.view addSubview:cover];
    [NSLayoutConstraint activateConstraints:@[
        [cover.leadingAnchor constraintEqualToAnchor:root.view.leadingAnchor],
        [cover.trailingAnchor constraintEqualToAnchor:root.view.trailingAnchor],
        [cover.topAnchor constraintEqualToAnchor:root.view.topAnchor],
        [cover.bottomAnchor constraintEqualToAnchor:root.view.bottomAnchor]
    ]];
    UILabel *title = [[UILabel alloc] init];
    title.text = @"MEGABONK";
    title.font = [UIFont systemFontOfSize:34 weight:UIFontWeightBlack];
    title.textColor = UIColor.whiteColor; title.textAlignment = NSTextAlignmentCenter;
    UILabel *sub = [[UILabel alloc] init];
    sub.text = @"iOS  /  Skin preview";
    sub.textColor = [UIColor colorWithRed:.70 green:.80 blue:.84 alpha:1];
    sub.font = [UIFont systemFontOfSize:14 weight:UIFontWeightMedium];
    sub.textAlignment = NSTextAlignmentCenter;
    UIButton *play = [self launcherButton:@"Play" color:[UIColor colorWithRed:.10 green:.48 blue:.55 alpha:1] action:@selector(closeLauncher)];
    UIButton *mods = [self launcherButton:@"Mods" color:[UIColor colorWithRed:.17 green:.24 blue:.27 alpha:1] action:@selector(openMenu)];
    UILabel *status = [[UILabel alloc] init];
    status.font = [UIFont systemFontOfSize:13];
    status.textColor = [UIColor colorWithRed:.75 green:.84 blue:.86 alpha:1];
    status.textAlignment = NSTextAlignmentCenter; status.numberOfLines = 2;
    UIStackView *stack = [[UIStackView alloc] initWithArrangedSubviews:@[title,sub,play,mods,status]];
    stack.axis = UILayoutConstraintAxisVertical;
    stack.spacing = 10;
    stack.alignment = UIStackViewAlignmentFill;
    stack.translatesAutoresizingMaskIntoConstraints = NO;
    [cover addSubview:stack];
    UILayoutGuide *g = cover.safeAreaLayoutGuide;
    NSLayoutConstraint *width = [stack.widthAnchor constraintEqualToConstant:320];
    width.priority = UILayoutPriorityDefaultHigh;
    [NSLayoutConstraint activateConstraints:@[
        [stack.centerXAnchor constraintEqualToAnchor:g.centerXAnchor],
        [stack.centerYAnchor constraintEqualToAnchor:g.centerYAnchor],
        [stack.leadingAnchor constraintGreaterThanOrEqualToAnchor:g.leadingAnchor constant:16],
        [stack.trailingAnchor constraintLessThanOrEqualToAnchor:g.trailingAnchor constant:-16],
        [stack.topAnchor constraintGreaterThanOrEqualToAnchor:g.topAnchor constant:8],
        [stack.bottomAnchor constraintLessThanOrEqualToAnchor:g.bottomAnchor constant:-8],
        width
    ]];
    self.overlay = cover; self.button = mods; self.statusLabel = status;
    [self updateStatus];
}
- (NSURL *)modsFolder:(NSError **)error {
    NSURL *docs = [[NSFileManager defaultManager] URLsForDirectory:NSDocumentDirectory inDomains:NSUserDomainMask].firstObject;
    if (!docs) return nil;
    NSURL *mods = [docs URLByAppendingPathComponent:@"Mods" isDirectory:YES];
    if (![[NSFileManager defaultManager] createDirectoryAtURL:mods withIntermediateDirectories:YES attributes:nil error:error]) return nil;
    return mods;
}
- (void)updateStatus {
    NSError *error = nil;
    NSURL *mods = [self modsFolder:&error];
    NSString *name = mods ? [NSString stringWithContentsOfURL:[mods URLByAppendingPathComponent:@"active.txt"] encoding:NSUTF8StringEncoding error:NULL] : nil;
    self.statusLabel.text = name.length > 0 && ![name isEqualToString:@"off"] ? @"Custom skin selected" : @"Original skin / no explicit mod selected";
}
- (BOOL)selectName:(NSString *)name folder:(NSURL *)mods {
    if (!mods) return NO;
    BOOL ok = [name writeToURL:[mods URLByAppendingPathComponent:@"active.txt"] atomically:YES encoding:NSUTF8StringEncoding error:NULL];
    if (ok) { skinSelectionGeneration++; [self updateStatus]; }
    return ok;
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
        message:@"Choose or import an iOS-converted skin ZIP before playing."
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
        BOOL ok = [self selectName:@"off" folder:mods];
        [self message:ok ? @"Original skin selected." : @"Couldn't save skin selection."];
    }]];
    NSURL *mods = [self modsFolder:NULL];
    NSArray<NSURL *> *items = mods ? [[NSFileManager defaultManager] contentsOfDirectoryAtURL:mods includingPropertiesForKeys:nil options:NSDirectoryEnumerationSkipsHiddenFiles error:NULL] : nil;
    int shown = 0;
    for (NSURL *entry in items) {
        if (![entry.pathExtension.lowercaseString isEqualToString:@"zip"] || shown++ >= 12) continue;
        NSString *name = entry.lastPathComponent;
        [menu addAction:[UIAlertAction actionWithTitle:name style:UIAlertActionStyleDefault handler:^(__unused UIAlertAction *a){
            BOOL ok = [self selectName:name folder:mods];
            [self message:ok ? @"Skin selected. Tap Play." : @"Couldn't select that skin."];
        }]];
    }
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
    NSString *original = [url.lastPathComponent stringByReplacingOccurrencesOfString:@":" withString:@"_"];
    original = [original stringByReplacingOccurrencesOfString:@"\\" withString:@"_"];
    if (original.length > 100) original = [@"skin-" stringByAppendingString:[original substringFromIndex:original.length-80]];
    NSString *name = [NSString stringWithFormat:@"%@-%@", [NSUUID.UUID.UUIDString substringToIndex:8], original];
    NSURL *dest = [mods URLByAppendingPathComponent:name];
    BOOL copied = mods && [[NSFileManager defaultManager] copyItemAtURL:url toURL:dest error:&error];
    if (scoped) [url stopAccessingSecurityScopedResource];
    BOOL selected = copied && [self selectName:name folder:mods];
    if (!selected && copied) [[NSFileManager defaultManager] removeItemAtURL:dest error:NULL];
    [self message:selected ? @"Skin imported and selected. Tap Play." : @"Couldn't import the ZIP. The previous selection is unchanged."];
}
@end

extern "C" void MegabonkShowSkinPicker(int visible) {
    dispatch_async(dispatch_get_main_queue(), ^{ [[MegabonkSkinPicker shared] show:visible != 0]; });
}

extern "C" int MegabonkSkinSelectionGeneration(void) { return skinSelectionGeneration; }
