#import <UIKit/UIKit.h>
#import <Foundation/Foundation.h>
#import <QuartzCore/QuartzCore.h>

static int skinSelectionGeneration = 0;
static const NSUInteger MaxSaveFile = 8U * 1024U * 1024U;
static const NSUInteger MaxBackup = 24U * 1024U * 1024U;
static NSString *const BackupFormat = @"megabonk-ios-progress-v1";
static UIColor *Ink(void) { return [UIColor colorWithRed:.035 green:.064 blue:.076 alpha:1]; }
static UIColor *Panel(void) { return [UIColor colorWithRed:.085 green:.145 blue:.165 alpha:1]; }
static UIColor *Accent(void) { return [UIColor colorWithRed:.09 green:.66 blue:.62 alpha:1]; }
static UIColor *Muted(void) { return [UIColor colorWithRed:.68 green:.79 blue:.81 alpha:1]; }
static NSArray<NSString *> *ProgressFiles(void) { return @[@"progression.json", @"stats.json"]; }

@interface MegabonkLauncherBackdrop : UIView
@end
@implementation MegabonkLauncherBackdrop
+ (Class)layerClass { return CAGradientLayer.class; }
- (instancetype)initWithFrame:(CGRect)frame {
    if ((self = [super initWithFrame:frame])) {
        CAGradientLayer *g = (CAGradientLayer *)self.layer;
        g.colors = @[(id)[UIColor colorWithRed:.10 green:.20 blue:.22 alpha:1].CGColor,(id)Ink().CGColor];
        g.startPoint = CGPointMake(0, 0); g.endPoint = CGPointMake(1, 1);
    }
    return self;
}
@end

@class MegabonkLauncherSettings;
typedef NS_ENUM(NSInteger, MegabonkPickerPurpose) { PickerNone, PickerSkin, PickerRestore, PickerExport };
@interface MegabonkSkinPicker : NSObject<UIDocumentPickerDelegate>
@property(nonatomic,strong) UIButton *button;
@property(nonatomic,strong) UIButton *playButton;
@property(nonatomic,strong) UIView *overlay;
@property(nonatomic,strong) UILabel *statusLabel;
@property(nonatomic,strong) UILabel *restoreLabel;
@property(nonatomic,strong) NSURL *exportFolder;
@property(nonatomic,assign) MegabonkPickerPurpose pickerPurpose;
@property(nonatomic,assign) BOOL played;
+ (instancetype)shared;
- (void)show:(BOOL)visible;
- (void)updateStatus;
- (void)openMenu;
- (NSURL *)modsFolder:(NSError **)error;
- (BOOL)selectName:(NSString *)name folder:(NSURL *)mods;
- (NSDictionary *)leaderboardSettings;
- (BOOL)writeLeaderboardName:(NSString *)name enabled:(BOOL)enabled;
- (BOOL)pendingRestore;
- (void)backupProgress;
- (void)pickRestore;
- (void)cancelRestore;
- (void)exportLogs;
- (void)message:(NSString *)message;
- (NSData *)boundedData:(NSURL *)url max:(NSUInteger)max;
@end

static UILabel *Text(NSString *title, CGFloat size, UIFontWeight weight, UIColor *color) {
    UILabel *label = [[UILabel alloc] init];
    label.text = title; label.font = [UIFont systemFontOfSize:size weight:weight];
    label.textColor = color; label.numberOfLines = 0;
    return label;
}
static NSString *CleanPlayerName(NSString *name) {
    if (![name isKindOfClass:NSString.class]) return @"";
    name = [name stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet];
    NSCharacterSet *allowed = [NSCharacterSet characterSetWithCharactersInString:@"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 _.-"];
    if (name.length < 1 || name.length > 24 || [name rangeOfCharacterFromSet:allowed.invertedSet].location != NSNotFound ||
        [name rangeOfCharacterFromSet:NSCharacterSet.alphanumericCharacterSet].location == NSNotFound)
        return @"";
    return name;
}

@interface MegabonkLauncherSettings : UITableViewController<UITextFieldDelegate>
@property(nonatomic,strong) UITextField *nameField;
@property(nonatomic,strong) UISwitch *submitSwitch;
@property(nonatomic,weak) MegabonkSkinPicker *owner;
@end
@implementation MegabonkLauncherSettings
- (instancetype)initWithOwner:(MegabonkSkinPicker *)owner {
    if ((self = [super initWithStyle:UITableViewStyleInsetGrouped])) {
        self.owner = owner;
        self.title = @"Settings";
        self.overrideUserInterfaceStyle = UIUserInterfaceStyleDark;
    }
    return self;
}
- (void)viewDidLoad {
    [super viewDidLoad];
    self.tableView.backgroundColor = Ink();
    self.navigationItem.rightBarButtonItem = [[UIBarButtonItem alloc] initWithBarButtonSystemItem:UIBarButtonSystemItemDone target:self action:@selector(done)];
    self.navigationController.navigationBar.tintColor = Accent();
    NSDictionary *s = [self.owner leaderboardSettings];
    self.nameField = [[UITextField alloc] init];
    self.nameField.text = s[@"playerName"];
    self.nameField.placeholder = @"Player name (1–24 characters)";
    self.nameField.textColor = UIColor.whiteColor;
    self.nameField.clearButtonMode = UITextFieldViewModeWhileEditing;
    self.nameField.autocapitalizationType = UITextAutocapitalizationTypeNone;
    self.nameField.autocorrectionType = UITextAutocorrectionTypeNo;
    self.nameField.spellCheckingType = UITextSpellCheckingTypeNo;
    self.nameField.returnKeyType = UIReturnKeyDone;
    self.nameField.delegate = self;
    [self.nameField addTarget:self action:@selector(nameChanged) forControlEvents:UIControlEventEditingChanged];
    self.submitSwitch = [[UISwitch alloc] init];
    self.submitSwitch.onTintColor = Accent();
    self.submitSwitch.on = [s[@"enabled"] boolValue];
    [self.submitSwitch addTarget:self action:@selector(toggleChanged) forControlEvents:UIControlEventValueChanged];
}
- (void)done { [self.view endEditing:YES]; [self dismissViewControllerAnimated:YES completion:nil]; }
- (BOOL)textFieldShouldReturn:(UITextField *)field { [field resignFirstResponder]; return YES; }
- (BOOL)textField:(UITextField *)field shouldChangeCharactersInRange:(NSRange)range replacementString:(NSString *)value {
    NSString *result = [field.text stringByReplacingCharactersInRange:range withString:value];
    NSCharacterSet *allowed = [NSCharacterSet characterSetWithCharactersInString:@"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 _.-"];
    return result.length <= 24 && [result rangeOfCharacterFromSet:allowed.invertedSet].location == NSNotFound;
}
- (void)nameChanged {
    NSString *name = CleanPlayerName(self.nameField.text);
    if (!name.length) [self.submitSwitch setOn:NO animated:YES];
    if (![self.owner writeLeaderboardName:name enabled:self.submitSwitch.on]) {
        [self.submitSwitch setOn:NO animated:YES];
        [self.owner message:@"Couldn't save leaderboard settings."];
    }
}
- (void)toggleChanged {
    NSString *name = CleanPlayerName(self.nameField.text);
    if (self.submitSwitch.on && !name.length) {
        [self.submitSwitch setOn:NO animated:YES];
        [self.owner message:@"Enter a player name before enabling score submissions."]; return;
    }
    if (![self.owner writeLeaderboardName:name enabled:self.submitSwitch.on]) {
        [self.submitSwitch setOn:NO animated:YES];
        [self.owner message:@"Couldn't save leaderboard settings."];
    }
}
- (NSInteger)numberOfSectionsInTableView:(UITableView *)table { return 3; }
- (NSInteger)tableView:(UITableView *)table numberOfRowsInSection:(NSInteger)section {
    return section == 0 ? 2 : section == 1 ? 3 : 1;
}
- (NSString *)tableView:(UITableView *)table titleForHeaderInSection:(NSInteger)section {
    return @[@"Leaderboard", @"Game progress", @"Diagnostics"][section];
}
- (NSString *)tableView:(UITableView *)table titleForFooterInSection:(NSInteger)section {
    if (section == 0) return @"Optional community rankings. No manual score submission. Enable only if you want your player name and eligible run results shared.";
    if (section == 1) return @"Backups contain your progression and stats only, not skins, controls or leaderboard identity. Restore applies before progress loads on the next cold launch.";
    return @"Export a sanitized boot log to Files; review it before sharing with others.";
}
- (UITableViewCell *)tableView:(UITableView *)table cellForRowAtIndexPath:(NSIndexPath *)path {
    UITableViewCell *cell = [[UITableViewCell alloc] initWithStyle:UITableViewCellStyleDefault reuseIdentifier:nil];
    cell.backgroundColor = Panel(); cell.textLabel.textColor = UIColor.whiteColor;
    if (path.section == 0 && path.row == 0) {
        [self.nameField removeFromSuperview];
        self.nameField.translatesAutoresizingMaskIntoConstraints = NO;
        [cell.contentView addSubview:self.nameField];
        UILayoutGuide *g = cell.contentView.layoutMarginsGuide;
        [NSLayoutConstraint activateConstraints:@[[self.nameField.leadingAnchor constraintEqualToAnchor:g.leadingAnchor],
            [self.nameField.trailingAnchor constraintEqualToAnchor:g.trailingAnchor],
            [self.nameField.topAnchor constraintEqualToAnchor:cell.contentView.topAnchor],
            [self.nameField.bottomAnchor constraintEqualToAnchor:cell.contentView.bottomAnchor]]];
        cell.selectionStyle = UITableViewCellSelectionStyleNone;
        return cell;
    }
    if (path.section == 0) {
        cell.textLabel.text = @"Submit scores automatically";
        cell.accessoryView = self.submitSwitch;
        cell.selectionStyle = UITableViewCellSelectionStyleNone;
        return cell;
    }
    if (path.section == 1 && path.row == 2 && ![self.owner pendingRestore]) {
        cell.textLabel.text = @"No restore pending"; cell.textLabel.textColor = Muted();
        cell.selectionStyle = UITableViewCellSelectionStyleNone; return cell;
    }
    NSArray *titles = path.section == 1 ? @[@"Export progress backup", @"Restore progress backup", @"Cancel pending restore"] : @[@"Export sanitized boot log"];
    cell.textLabel.text = titles[path.row];
    cell.textLabel.numberOfLines = 2;
    cell.accessoryType = UITableViewCellAccessoryDisclosureIndicator;
    return cell;
}
- (void)tableView:(UITableView *)table didSelectRowAtIndexPath:(NSIndexPath *)path {
    [table deselectRowAtIndexPath:path animated:YES];
    [self.view endEditing:YES];
    if (path.section == 1 && path.row == 0) [self.owner backupProgress];
    if (path.section == 1 && path.row == 1) [self.owner pickRestore];
    if (path.section == 1 && path.row == 2 && [self.owner pendingRestore]) {
        [self.owner cancelRestore]; [table reloadData];
    }
    if (path.section == 2) [self.owner exportLogs];
}
- (void)viewWillAppear:(BOOL)animated { [super viewWillAppear:animated]; [self.tableView reloadData]; }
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
    [b setTitleColor:Muted() forState:UIControlStateDisabled];
    b.titleLabel.font = [UIFont systemFontOfSize:19 weight:UIFontWeightSemibold];
    b.backgroundColor = color;
    b.layer.cornerRadius = 14;
    [b.heightAnchor constraintEqualToConstant:54].active = YES;
    [b addTarget:self action:action forControlEvents:UIControlEventTouchUpInside];
    return b;
}
- (void)closeLauncher {
    if ([self pendingRestore]) { [self message:@"Restart the app to apply the pending restore, or cancel it in Settings."]; return; }
    self.played = YES;
    [self show:NO];
}
- (void)show:(BOOL)visible {
    if (!visible) {
        [self.overlay removeFromSuperview];
        self.overlay = nil; self.statusLabel = nil; self.restoreLabel = nil;
        self.button = nil; self.playButton = nil;
        return;
    }
    UIViewController *root = [self root];
    if (self.played || !root || self.overlay.superview) return;
    UIView *cover = [[MegabonkLauncherBackdrop alloc] initWithFrame:CGRectZero];
    cover.translatesAutoresizingMaskIntoConstraints = NO;
    cover.userInteractionEnabled = YES; cover.overrideUserInterfaceStyle = UIUserInterfaceStyleDark;
    [root.view addSubview:cover];
    [NSLayoutConstraint activateConstraints:@[
        [cover.leadingAnchor constraintEqualToAnchor:root.view.leadingAnchor],
        [cover.trailingAnchor constraintEqualToAnchor:root.view.trailingAnchor],
        [cover.topAnchor constraintEqualToAnchor:root.view.topAnchor],
        [cover.bottomAnchor constraintEqualToAnchor:root.view.bottomAnchor]
    ]];
    UILayoutGuide *g = cover.safeAreaLayoutGuide;
    UIScrollView *scroll = [[UIScrollView alloc] init];
    scroll.translatesAutoresizingMaskIntoConstraints = NO;
    scroll.alwaysBounceVertical = NO; scroll.showsVerticalScrollIndicator = YES;
    [cover addSubview:scroll];
    [NSLayoutConstraint activateConstraints:@[[scroll.leadingAnchor constraintEqualToAnchor:g.leadingAnchor],
        [scroll.trailingAnchor constraintEqualToAnchor:g.trailingAnchor], [scroll.topAnchor constraintEqualToAnchor:g.topAnchor],
        [scroll.bottomAnchor constraintEqualToAnchor:g.bottomAnchor]]];

    UILabel *eyebrow = Text(@"UNOFFICIAL PORT   /   iOS",12,UIFontWeightBold,Accent());
    UILabel *title = Text(@"MEGABONK",40,UIFontWeightBlack,UIColor.whiteColor);
    title.adjustsFontSizeToFitWidth = YES; title.minimumScaleFactor = .65; title.numberOfLines = 1;
    UILabel *sub = Text(@"Survive. Progress. Make it yours.",15,UIFontWeightMedium,Muted());
    UILabel *hint = Text(@"Native touch controls · Community skins",12,UIFontWeightRegular,Muted());
    UIStackView *hero = [[UIStackView alloc] initWithArrangedSubviews:@[eyebrow,title,sub,hint]];
    hero.axis = UILayoutConstraintAxisVertical; hero.spacing = 8;
    UIButton *play = [self launcherButton:@"▶  Play" color:[UIColor colorWithRed:.07 green:.47 blue:.45 alpha:1] action:@selector(closeLauncher)];
    UIButton *mods = [self launcherButton:@"Mods" color:Panel() action:@selector(openMenu)];
    UIButton *settings = [self launcherButton:@"Settings" color:Panel() action:@selector(openSettings)];
    UILabel *status = Text(@"",13,UIFontWeightMedium,Muted());
    UILabel *restore = Text(@"",12,UIFontWeightRegular,Muted());
    UIStackView *actions = [[UIStackView alloc] initWithArrangedSubviews:@[play,mods,settings,status,restore]];
    actions.axis = UILayoutConstraintAxisVertical; actions.spacing = 10;
    UIStackView *content = [[UIStackView alloc] initWithArrangedSubviews:@[hero,actions]];
    BOOL wide = CGRectGetWidth(root.view.bounds) >= 620;
    content.axis = wide ? UILayoutConstraintAxisHorizontal : UILayoutConstraintAxisVertical;
    content.spacing = wide ? 30 : 20; content.alignment = wide ? UIStackViewAlignmentCenter : UIStackViewAlignmentFill;
    content.distribution = wide ? UIStackViewDistributionFillEqually : UIStackViewDistributionFill;
    content.translatesAutoresizingMaskIntoConstraints = NO;
    [scroll addSubview:content];
    UILayoutGuide *cl = scroll.contentLayoutGuide, *fl = scroll.frameLayoutGuide;
    NSLayoutConstraint *targetWidth = [content.widthAnchor constraintEqualToAnchor:fl.widthAnchor constant:-56];
    targetWidth.priority = UILayoutPriorityDefaultHigh;
    NSLayoutConstraint *centerY = [content.centerYAnchor constraintEqualToAnchor:cl.centerYAnchor];
    centerY.priority = UILayoutPriorityDefaultHigh;
    [NSLayoutConstraint activateConstraints:@[
        [cl.widthAnchor constraintEqualToAnchor:fl.widthAnchor],
        [cl.heightAnchor constraintGreaterThanOrEqualToAnchor:fl.heightAnchor],
        [content.leadingAnchor constraintGreaterThanOrEqualToAnchor:cl.leadingAnchor constant:16],
        [content.trailingAnchor constraintLessThanOrEqualToAnchor:cl.trailingAnchor constant:-16],
        [content.centerXAnchor constraintEqualToAnchor:cl.centerXAnchor],
        [content.topAnchor constraintGreaterThanOrEqualToAnchor:cl.topAnchor constant:16],
        [content.bottomAnchor constraintLessThanOrEqualToAnchor:cl.bottomAnchor constant:-16],
        [content.widthAnchor constraintLessThanOrEqualToConstant:760],
        centerY, targetWidth
    ]];
    // Prefer the viewport height, but allow the scroll content to expand when compact.
    NSLayoutConstraint *height = [cl.heightAnchor constraintEqualToAnchor:fl.heightAnchor];
    height.priority = UILayoutPriorityDefaultLow; height.active = YES;
    self.overlay = cover; self.button = mods; self.playButton = play; self.statusLabel = status; self.restoreLabel = restore;
    [self updateStatus];
}
- (NSURL *)documents {
    return [[[NSFileManager defaultManager] URLsForDirectory:NSDocumentDirectory inDomains:NSUserDomainMask].firstObject URLByResolvingSymlinksInPath];
}
- (NSURL *)settingsFolder {
    NSURL *docs = [self documents];
    if (!docs) return nil;
    NSURL *dir = [docs URLByAppendingPathComponent:@"MegabonkIOS" isDirectory:YES];
    if (![[NSFileManager defaultManager] createDirectoryAtURL:dir withIntermediateDirectories:YES attributes:nil error:NULL]) return nil;
    if (![[dir.URLByResolvingSymlinksInPath path] isEqualToString:[dir path]]) return nil;
    return dir;
}
- (NSDictionary *)leaderboardSettings {
    NSURL *url = [[self settingsFolder] URLByAppendingPathComponent:@"leaderboard-settings.json"];
    NSData *data = url ? [self boundedData:url max:4096] : nil;
    id obj = data ? [NSJSONSerialization JSONObjectWithData:data options:0 error:NULL] : nil;
    NSDictionary *s = [obj isKindOfClass:NSDictionary.class] ? obj : @{};
    NSString *name = CleanPlayerName(s[@"playerName"]);
    BOOL flag = [s[@"enabled"] isKindOfClass:NSNumber.class] && CFGetTypeID((__bridge CFTypeRef)s[@"enabled"]) == CFBooleanGetTypeID() && [s[@"enabled"] boolValue];
    return @{@"enabled": @(flag && name.length > 0), @"playerName": name};
}
- (BOOL)writeLeaderboardName:(NSString *)name enabled:(BOOL)enabled {
    name = CleanPlayerName(name);
    NSURL *url = [[self settingsFolder] URLByAppendingPathComponent:@"leaderboard-settings.json"];
    NSData *data = [NSJSONSerialization dataWithJSONObject:@{@"enabled": @(enabled && name.length > 0), @"playerName": name} options:0 error:NULL];
    return url && data && [data writeToURL:url options:NSDataWritingAtomic error:NULL];
}
- (void)openSettings {
    UIViewController *host = [self top];
    if (!host || host.presentedViewController) return;
    MegabonkLauncherSettings *vc = [[MegabonkLauncherSettings alloc] initWithOwner:self];
    UINavigationController *nav = [[UINavigationController alloc] initWithRootViewController:vc];
    nav.overrideUserInterfaceStyle = UIUserInterfaceStyleDark;
    nav.modalPresentationStyle = UIModalPresentationFormSheet;
    [host presentViewController:nav animated:YES completion:nil];
}
- (NSURL *)modsFolder:(NSError **)error {
    NSURL *docs = [self documents];
    if (!docs) return nil;
    NSURL *mods = [docs URLByAppendingPathComponent:@"Mods" isDirectory:YES];
    if (![[NSFileManager defaultManager] createDirectoryAtURL:mods withIntermediateDirectories:YES attributes:nil error:error]) return nil;
    return mods;
}
- (NSURL *)pendingURL { return [[self settingsFolder] URLByAppendingPathComponent:@"pending-progress-restore.json"]; }
- (BOOL)pendingRestore {
    NSURL *url = [self pendingURL];
    return url && [[NSFileManager defaultManager] fileExistsAtPath:url.path];
}
- (void)updateStatus {
    NSError *error = nil;
    NSURL *mods = [self modsFolder:&error];
    NSString *name = mods ? [NSString stringWithContentsOfURL:[mods URLByAppendingPathComponent:@"active.txt"] encoding:NSUTF8StringEncoding error:NULL] : nil;
    self.statusLabel.text = name.length > 0 && ![name isEqualToString:@"off"] ? @"• Custom skin selected" : @"• Original skin";
    BOOL pending = [self pendingRestore]; self.playButton.enabled = !pending;
    NSURL *statusURL = [[self settingsFolder] URLByAppendingPathComponent:@"restore-status.txt"];
    NSData *statusData = statusURL ? [self boundedData:statusURL max:1024] : nil;
    NSString *status = statusData ? [[NSString alloc] initWithData:statusData encoding:NSUTF8StringEncoding] : nil;
    if (pending) self.restoreLabel.text = @"Restore pending · Restart the app";
    else if ([status isEqualToString:@"restored"]) self.restoreLabel.text = @"Progress restored successfully";
    else if ([status isEqualToString:@"rejected"]) self.restoreLabel.text = @"Backup rejected · Existing progress kept";
    else self.restoreLabel.text = @"";
    self.restoreLabel.hidden = self.restoreLabel.text.length == 0;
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
        UIAlertController *alert = [UIAlertController alertControllerWithTitle:@"Megabonk iOS" message:message preferredStyle:UIAlertControllerStyleAlert];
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
            self.pickerPurpose = PickerSkin; picker.delegate = self; picker.allowsMultipleSelection = NO;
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
- (NSData *)boundedData:(NSURL *)url max:(NSUInteger)max {
    if (!url) return nil;
    NSNumber *size = nil, *regular = nil, *symlink = nil;
    if (![url getResourceValue:&size forKey:NSURLFileSizeKey error:NULL] ||
        ![url getResourceValue:&regular forKey:NSURLIsRegularFileKey error:NULL] ||
        ![url getResourceValue:&symlink forKey:NSURLIsSymbolicLinkKey error:NULL] ||
        !regular.boolValue || symlink.boolValue || size.unsignedLongLongValue == 0 || size.unsignedLongLongValue > max) return nil;
    NSData *data = [NSData dataWithContentsOfURL:url options:0 error:NULL];
    return data.length > 0 && data.length <= max ? data : nil;
}
- (void)finishExport {
    if (self.exportFolder) [[NSFileManager defaultManager] removeItemAtURL:self.exportFolder error:NULL];
    self.exportFolder = nil; self.pickerPurpose = PickerNone;
}
- (void)exportData:(NSData *)data name:(NSString *)name {
    UIViewController *host = [self top];
    if (!host || host.isBeingDismissed || !data.length || self.pickerPurpose != PickerNone) return;
    NSURL *folder = [[NSURL fileURLWithPath:NSTemporaryDirectory() isDirectory:YES]
        URLByAppendingPathComponent:[@"megabonk-export-" stringByAppendingString:NSUUID.UUID.UUIDString] isDirectory:YES];
    NSURL *url = [folder URLByAppendingPathComponent:name];
    if (![[NSFileManager defaultManager] createDirectoryAtURL:folder withIntermediateDirectories:YES attributes:nil error:NULL] ||
        ![data writeToURL:url options:NSDataWritingAtomic error:NULL]) {
        [[NSFileManager defaultManager] removeItemAtURL:folder error:NULL]; [self message:@"Couldn't create export file."]; return;
    }
    self.exportFolder = folder; self.pickerPurpose = PickerExport;
    UIDocumentPickerViewController *picker = [[UIDocumentPickerViewController alloc] initForExportingURLs:@[url] asCopy:YES];
    picker.delegate = self;
    [host presentViewController:picker animated:YES completion:nil];
}
- (void)backupProgress {
    if ([self pendingRestore]) { [self message:@"Cancel or apply the pending restore before exporting."]; return; }
    NSData *profileData = [self boundedData:[[self settingsFolder] URLByAppendingPathComponent:@"active-profile.json"] max:2048];
    id profileObject = profileData ? [NSJSONSerialization JSONObjectWithData:profileData options:0 error:NULL] : nil;
    NSDictionary *meta = [profileObject isKindOfClass:NSDictionary.class] ? profileObject : nil;
    NSString *profile = [meta[@"profile"] isKindOfClass:NSString.class] ? meta[@"profile"] : nil;
    NSCharacterSet *digits = [NSCharacterSet characterSetWithCharactersInString:@"0123456789"];
    if (!profile.length || profile.length > 20 || [profile rangeOfCharacterFromSet:digits.invertedSet].location != NSNotFound) {
        [self message:@"No loaded game progress available yet."]; return;
    }
    NSURL *folder = [[[[self documents] URLByAppendingPathComponent:@"Saves" isDirectory:YES] URLByAppendingPathComponent:@"CloudDir" isDirectory:YES] URLByAppendingPathComponent:profile isDirectory:YES];
    if (![[folder.URLByResolvingSymlinksInPath path] isEqualToString:folder.path]) { [self message:@"Invalid progress folder."]; return; }
    NSMutableDictionary *files = [NSMutableDictionary dictionary];
    for (NSString *name in ProgressFiles()) {
        NSURL *primary = [folder URLByAppendingPathComponent:name];
        id flag = [name isEqualToString:@"stats.json"] ? meta[@"statsBackup"] : meta[@"progressionBackup"];
        BOOL recovered = [flag isKindOfClass:NSNumber.class] && [flag boolValue];
        NSURL *source = !recovered && [[NSFileManager defaultManager] fileExistsAtPath:primary.path] ? primary : [folder URLByAppendingPathComponent:[name stringByAppendingString:@".bak"]];
        NSData *data = [self boundedData:source max:MaxSaveFile];
        if (!data.length) { [self message:@"Both saved progression and stats are required. Play and save the game first."]; return; }
        files[name] = [data base64EncodedStringWithOptions:0];
    }
    NSDictionary *pack = @{@"format":BackupFormat, @"files":files};
    NSData *data = [NSJSONSerialization dataWithJSONObject:pack options:NSJSONWritingPrettyPrinted error:NULL];
    if (!data || data.length > MaxBackup) { [self message:@"Couldn't create a valid progress backup."]; return; }
    [self exportData:data name:@"Megabonk-progress-backup.json"];
}
- (void)pickRestore {
    UIViewController *host = [self top];
    if (!host || self.pickerPurpose != PickerNone) return;
    self.pickerPurpose = PickerRestore;
    UIDocumentPickerViewController *picker = [[UIDocumentPickerViewController alloc]
        initWithDocumentTypes:@[@"public.json"] inMode:UIDocumentPickerModeImport];
    picker.delegate = self; picker.allowsMultipleSelection = NO;
    [host presentViewController:picker animated:YES completion:nil];
}
- (void)cancelRestore {
    NSURL *url = [self pendingURL];
    if (url && [[NSFileManager defaultManager] removeItemAtURL:url error:NULL]) {
        [self updateStatus]; [self message:@"Pending restore canceled. Current progress is unchanged."];
    } else [self message:@"Couldn't cancel the pending restore."];
}
- (void)stageRestore:(NSURL *)url {
    BOOL scoped = [url startAccessingSecurityScopedResource];
    NSData *data = [url.pathExtension.lowercaseString isEqualToString:@"json"] ? [self boundedData:url max:MaxBackup] : nil;
    if (scoped) [url stopAccessingSecurityScopedResource];
    id obj = data ? [NSJSONSerialization JSONObjectWithData:data options:0 error:NULL] : nil;
    NSDictionary *pack = [obj isKindOfClass:NSDictionary.class] ? obj : nil;
    NSDictionary *files = [pack[@"files"] isKindOfClass:NSDictionary.class] ? pack[@"files"] : nil;
    BOOL valid = [pack[@"format"] isEqual:BackupFormat] && pack.count == 2 && files.count == 2;
    for (NSString *name in ProgressFiles()) {
        NSString *base64 = [files[name] isKindOfClass:NSString.class] ? files[name] : nil;
        NSData *payload = base64 && base64.length <= (MaxSaveFile * 4U / 3U + 8U) ? [[NSData alloc] initWithBase64EncodedString:base64 options:0] : nil;
        if (!payload.length || payload.length > MaxSaveFile) valid = NO;
    }
    if (!valid) { [self message:@"Choose a valid Megabonk progress backup JSON."]; return; }
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(.35 * NSEC_PER_SEC)), dispatch_get_main_queue(), ^{
        UIViewController *host = [self top]; if (!host || host.isBeingDismissed) return;
        UIAlertController *a = [UIAlertController alertControllerWithTitle:@"Restore game progress?"
            message:@"This schedules the selected progression and stats backup for the next cold launch. A copy of existing progress will be kept before restoration. Quit this app completely and open it again to apply."
            preferredStyle:UIAlertControllerStyleAlert];
        [a addAction:[UIAlertAction actionWithTitle:@"Cancel" style:UIAlertActionStyleCancel handler:nil]];
        [a addAction:[UIAlertAction actionWithTitle:@"Schedule restore" style:UIAlertActionStyleDefault handler:^(__unused UIAlertAction *action) {
            NSURL *pending = [self pendingURL];
            NSDictionary *staging = @{@"transaction": NSUUID.UUID.UUIDString, @"backup": pack};
            NSData *staged = [NSJSONSerialization dataWithJSONObject:staging options:0 error:NULL];
            BOOL ok = pending && staged && staged.length <= MaxBackup && [staged writeToURL:pending options:NSDataWritingAtomic error:NULL];
            [self updateStatus];
            [self message:ok ? @"Restore scheduled. Fully close the app and reopen it. Play is disabled until restoration or cancellation." : @"Couldn't stage restore. Current progress is unchanged."];
        }]];
        [host presentViewController:a animated:YES completion:nil];
    });
}
- (NSString *)sanitizedLogNamed:(NSString *)filename {
    NSURL *url = [[self documents] URLByAppendingPathComponent:filename];
    NSNumber *regular = nil, *symlink = nil;
    if (![url getResourceValue:&regular forKey:NSURLIsRegularFileKey error:NULL] || !regular.boolValue ||
        ![url getResourceValue:&symlink forKey:NSURLIsSymbolicLinkKey error:NULL] || symlink.boolValue) {
        return nil;
    }
    NSFileHandle *handle = [NSFileHandle fileHandleForReadingFromURL:url error:NULL];
    if (!handle) return nil;
    // Unity's Xcode build disables Objective-C exceptions. Use the iOS 13+
    // error-returning Foundation APIs (deployment target is iOS 15).
    NSData *data = nil;
    unsigned long long end = 0;
    const NSUInteger maxBytes = 512U * 1024U;
    if ([handle seekToEndReturningOffset:&end error:NULL] &&
        [handle seekToOffset:end > maxBytes ? end - maxBytes : 0 error:NULL]) {
        data = [handle readDataUpToLength:maxBytes error:NULL];
    }
    [handle closeAndReturnError:NULL];
    NSString *raw = data ? [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding] : nil;
    if (!raw) raw = data ? [[NSString alloc] initWithData:data encoding:NSISOLatin1StringEncoding] : nil;
    if (!raw.length) return nil;
    // Export only allowlisted diagnostic categories, not arbitrary application messages.
    NSRegularExpression *category = [NSRegularExpression regularExpressionWithPattern:@"^\\d{4}-\\d{2}-\\d{2}T[^ ]+ \\[(Error|Exception|Warning|Assert)\\] ([A-Za-z][A-Za-z0-9_.]{0,80})" options:0 error:NULL];
    NSRegularExpression *stack = [NSRegularExpression regularExpressionWithPattern:@"^\\s*(?:at )?([A-Za-z_][A-Za-z0-9_.$+]{1,120})\\s*\\(" options:0 error:NULL];
    NSRegularExpression *marker = [NSRegularExpression regularExpressionWithPattern:@"(?:^| )((?:IOS_|SKIN_|\\[IosBootLog\\] sceneLoaded )[A-Za-z0-9_]{1,80})" options:0 error:NULL];
    NSMutableString *clean = [NSMutableString stringWithString:@"Megabonk iOS sanitized diagnostics\nPrivate values and arbitrary message text omitted.\n"];
    NSUInteger lineCount = 0;
    for (NSString *line in [raw componentsSeparatedByCharactersInSet:NSCharacterSet.newlineCharacterSet]) {
        if (++lineCount > 6000 || clean.length > 160U * 1024U) break;
        NSRange span = NSMakeRange(0, line.length);
        NSTextCheckingResult *m = [category firstMatchInString:line options:0 range:span];
        if (m.numberOfRanges == 3) {
            NSString *first = [line substringWithRange:[m rangeAtIndex:2]];
            // Preserve known exception names, never arbitrary first words like account names.
            NSString *kind = ([first hasSuffix:@"Exception"] || [first hasSuffix:@"Error"]) ? first : @"[message omitted]";
            [clean appendFormat:@"%@ %@\n",[line substringWithRange:[m rangeAtIndex:1]],kind]; continue;
        }
        m = [marker firstMatchInString:line options:0 range:span];
        if (m.numberOfRanges == 2) { [clean appendFormat:@"%@\n",[line substringWithRange:[m rangeAtIndex:1]]]; continue; }
        m = [stack firstMatchInString:line options:0 range:span];
        if (m.numberOfRanges == 2) {
            NSString *method = [line substringWithRange:[m rangeAtIndex:1]];
            if ([method containsString:@"."]) [clean appendFormat:@"  %@(...)\n",method];
        }
    }
    return clean;
}
- (void)exportLogs {
    NSString *previous = [self sanitizedLogNamed:@"previous-boot.log"];
    NSString *current = [self sanitizedLogNamed:@"boot.log"];
    if (!previous.length && !current.length) { [self message:@"No diagnostic log is available yet."]; return; }
    NSString *combined = [NSString stringWithFormat:@"## Previous launch\n%@\n## Current launch\n%@", previous ?: @"Unavailable", current ?: @"Unavailable"];
    [self exportData:[combined dataUsingEncoding:NSUTF8StringEncoding] name:@"Megabonk-diagnostics.log"];
}
- (void)documentPickerWasCancelled:(UIDocumentPickerViewController *)controller {
    if (self.pickerPurpose == PickerExport) [self finishExport]; else self.pickerPurpose = PickerNone;
}
- (void)documentPicker:(UIDocumentPickerViewController *)controller didPickDocumentsAtURLs:(NSArray<NSURL *> *)urls {
    MegabonkPickerPurpose purpose = self.pickerPurpose;
    if (purpose == PickerExport) { [self finishExport]; [self message:@"Export saved."]; return; }
    self.pickerPurpose = PickerNone;
    NSURL *url = urls.firstObject;
    if (purpose == PickerRestore) { if (url) [self stageRestore:url]; return; }
    if (purpose != PickerSkin) return;
    if (!url || ![url.pathExtension.lowercaseString isEqualToString:@"zip"]) {
        [self message:@"Choose a skin ZIP."]; return;
    }
    NSError *error = nil;
    BOOL scoped = [url startAccessingSecurityScopedResource];
    NSNumber *size = nil, *regular = nil, *symlink = nil;
    BOOL readable = [url getResourceValue:&size forKey:NSURLFileSizeKey error:&error] &&
        [url getResourceValue:&regular forKey:NSURLIsRegularFileKey error:NULL] &&
        [url getResourceValue:&symlink forKey:NSURLIsSymbolicLinkKey error:NULL];
    if (!readable || !regular.boolValue || symlink.boolValue || !size || size.unsignedLongLongValue == 0 || size.unsignedLongLongValue > 64ULL * 1024 * 1024) {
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
