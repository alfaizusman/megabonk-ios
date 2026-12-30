#import <UIKit/UIKit.h>
#import <Foundation/Foundation.h>
#import <QuartzCore/QuartzCore.h>
#include <climits>
#include <cmath>

static int skinSelectionGeneration = 0;
static const NSUInteger MaxSaveFile = 8U * 1024U * 1024U;
static const NSUInteger MaxBackup = 24U * 1024U * 1024U;
static NSString *const BackupFormat = @"megabonk-ios-progress-v1";
static NSString *const LauncherMotionKey = @"megabonk.launcher.reduceMotion";
static NSString *const LauncherHapticsKey = @"megabonk.launcher.haptics";
static BOOL LauncherMotionReduced(void) {
    return UIAccessibilityIsReduceMotionEnabled() || [NSUserDefaults.standardUserDefaults boolForKey:LauncherMotionKey];
}
static BOOL LauncherHapticsEnabled(void) {
    id value=[NSUserDefaults.standardUserDefaults objectForKey:LauncherHapticsKey];
    return value==nil || [value boolValue];
}
static NSString *CleanLabel(id value, NSUInteger max) {
    if (![value isKindOfClass:NSString.class]) return @"";
    NSString *input=[(NSString *)value stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet];
    if (input.length>max) return @"";
    NSArray *parts=[input componentsSeparatedByCharactersInSet:NSCharacterSet.controlCharacterSet];
    return [parts componentsJoinedByString:@" "];
}
static UIColor *Ink(void) { return [UIColor colorWithRed:.07 green:.065 blue:.06 alpha:1]; }
static UIColor *Panel(void) { return [UIColor colorWithRed:.16 green:.14 blue:.12 alpha:.94]; }
static UIColor *Accent(void) { return [UIColor colorWithRed:.94 green:.65 blue:.32 alpha:1]; }
static UIColor *Muted(void) { return [UIColor colorWithRed:.79 green:.74 blue:.68 alpha:1]; }
static UIColor *Bone(void) { return [UIColor colorWithRed:.77 green:.72 blue:.64 alpha:1]; }
static BOOL SafeLeaf(NSString *name) {
    return name.length > 0 && name.length <= 180 && [name isEqualToString:name.lastPathComponent] &&
        [name.pathExtension.lowercaseString isEqualToString:@"zip"] &&
        [name rangeOfCharacterFromSet:[NSCharacterSet characterSetWithCharactersInString:@"/\\:\r\n"]].location == NSNotFound;
}
static UIImage *ResizeArtwork(UIImage *image, CGFloat limit) {
    if(!image || image.size.width<=0 || image.size.height<=0) return nil;
    CGFloat scale=MIN(1.0,limit/MAX(image.size.width,image.size.height));
    CGSize size=CGSizeMake(MAX(1,floor(image.size.width*scale)),MAX(1,floor(image.size.height*scale)));
    UIGraphicsImageRendererFormat *format=[UIGraphicsImageRendererFormat defaultFormat];
    format.scale=1; format.opaque=YES;
    UIGraphicsImageRenderer *renderer=[[UIGraphicsImageRenderer alloc] initWithSize:size format:format];
    return [renderer imageWithActions:^(__unused UIGraphicsImageRendererContext *ctx) {
        [image drawInRect:(CGRect){CGPointZero,size}];
    }];
}
static NSCache<NSString *,UIImage *> *ArtworkCache(void) {
    static NSCache<NSString *,UIImage *> *cache; static dispatch_once_t once;
    dispatch_once(&once,^{cache=[[NSCache alloc] init]; cache.countLimit=5; cache.totalCostLimit=32*1024*1024;});
    return cache;
}
static NSString *ArtworkPath(NSString *theme) {
    return [[NSBundle mainBundle].bundlePath stringByAppendingPathComponent:
        [NSString stringWithFormat:@"Data/Raw/MegabonkLauncher/%@.jpg",theme]];
}
static UIImage *Artwork(NSString *theme) {
    NSCache<NSString *,UIImage *> *cache=ArtworkCache();
    UIImage *hit=[cache objectForKey:theme]; if(hit) return hit;
    NSString *path=ArtworkPath(theme);
    UIImage *loaded=[UIImage imageWithContentsOfFile:path];
    UIImage *image=ResizeArtwork(loaded,2048);
    if(image) [cache setObject:image forKey:theme cost:(NSUInteger)(image.size.width*image.size.height*4)];
    return image;
}
static UIImage *Glyph(NSString *kind, UIColor *color) {
    static NSCache<NSString *,UIImage *> *cache; static dispatch_once_t once;
    dispatch_once(&once,^{cache=[[NSCache alloc] init]; cache.countLimit=32;});
    NSString *key=[NSString stringWithFormat:@"%@/%@",kind,color.description];
    UIImage *hit=[cache objectForKey:key]; if(hit) return hit;
    UIGraphicsImageRenderer *r = [[UIGraphicsImageRenderer alloc] initWithSize:CGSizeMake(26,26)];
    UIImage *image=[r imageWithActions:^(__unused UIGraphicsImageRendererContext *ctx) {
        [color setStroke]; [color setFill];
        UIBezierPath *p = [UIBezierPath bezierPath]; p.lineWidth=1.6; p.lineCapStyle=kCGLineCapRound; p.lineJoinStyle=kCGLineJoinRound;
        if ([kind isEqualToString:@"sword"]) {
            [p moveToPoint:CGPointMake(19,2)]; [p addLineToPoint:CGPointMake(24,7)]; [p addLineToPoint:CGPointMake(12,19)]; [p addLineToPoint:CGPointMake(7,14)]; [p closePath]; [p stroke];
            [p moveToPoint:CGPointMake(5,12)]; [p addLineToPoint:CGPointMake(14,21)]; [p moveToPoint:CGPointMake(8,18)]; [p addLineToPoint:CGPointMake(3,23)]; [p stroke];
        } else if ([kind isEqualToString:@"chest"]) {
            p=[UIBezierPath bezierPathWithRoundedRect:CGRectMake(2,5,22,17) cornerRadius:3]; p.lineWidth=1.6; [p stroke];
            [p removeAllPoints]; [p moveToPoint:CGPointMake(2,12)]; [p addLineToPoint:CGPointMake(24,12)]; [p stroke];
            [p removeAllPoints]; [p moveToPoint:CGPointMake(7,6)]; [p addLineToPoint:CGPointMake(7,21)]; [p moveToPoint:CGPointMake(19,6)]; [p addLineToPoint:CGPointMake(19,21)]; [p stroke];
            p=[UIBezierPath bezierPathWithRoundedRect:CGRectMake(10,10,6,7) cornerRadius:1]; [p fill];
        } else if ([kind isEqualToString:@"skull"]) {
            p=[UIBezierPath bezierPathWithRoundedRect:CGRectMake(3,2,20,18) cornerRadius:8]; [p fill];
            [[UIColor colorWithWhite:.1 alpha:1] setFill];
            [[UIBezierPath bezierPathWithOvalInRect:CGRectMake(7,8,5,5)] fill]; [[UIBezierPath bezierPathWithOvalInRect:CGRectMake(14,8,5,5)] fill];
            [color setFill]; [[UIBezierPath bezierPathWithRoundedRect:CGRectMake(8,18,10,6) cornerRadius:1] fill];
        } else {
            UIImage *symbol=[UIImage systemImageNamed:kind];
            [[symbol imageWithTintColor:color renderingMode:UIImageRenderingModeAlwaysOriginal] drawInRect:CGRectMake(2,2,22,22)];
        }
    }];
    if(image) [cache setObject:image forKey:key];
    return image;
}
@interface MegabonkLauncherBackdrop : UIView
@property(nonatomic,copy) NSString *theme;
@property(nonatomic,strong) UIImageView *art;
@property(nonatomic,strong) UIImageView *artFill;
@property(nonatomic,strong) CAGradientLayer *artMask;
@property(nonatomic,strong) CAGradientLayer *shade;
- (void)setArtTheme:(NSString *)theme animated:(BOOL)animated;
@end
@implementation MegabonkLauncherBackdrop
- (instancetype)initWithFrame:(CGRect)frame {
    if ((self=[super initWithFrame:frame])) {
        self.backgroundColor=Ink(); self.clipsToBounds=YES;
        self.artFill=[[UIImageView alloc] initWithFrame:self.bounds]; self.artFill.contentMode=UIViewContentModeScaleAspectFill;
        self.artFill.clipsToBounds=YES; self.artFill.alpha=.65; [self addSubview:self.artFill];
        self.artMask=[CAGradientLayer layer];
        self.art=[[UIImageView alloc] initWithFrame:self.bounds]; self.art.contentMode=UIViewContentModeScaleAspectFill; self.art.clipsToBounds=YES;
        [self addSubview:self.art]; self.shade=[CAGradientLayer layer]; [self.layer addSublayer:self.shade];

    } return self;
}
- (void)setArtTheme:(NSString *)theme animated:(BOOL)animated {
    if([self.theme isEqualToString:theme] && self.art.image) return;
    self.theme=theme; UIImage *image=Artwork(theme);
    BOOL home=[theme isEqualToString:@"home"];
    self.artFill.image=home?ResizeArtwork(image,48):nil; self.artFill.hidden=!home;
    self.art.layer.mask=home?self.artMask:nil;
    self.art.contentMode=home?UIViewContentModeScaleAspectFit:UIViewContentModeScaleAspectFill;
    void (^changes)(void)=^{ self.art.image=image; };
    if (animated && !LauncherMotionReduced()) [UIView transitionWithView:self.art duration:.20 options:UIViewAnimationOptionTransitionCrossDissolve animations:changes completion:nil];
    else changes();
    self.shade.startPoint=CGPointMake(.5,0); self.shade.endPoint=CGPointMake(.5,1);
    self.shade.colors=home ? @[(id)[UIColor colorWithWhite:0 alpha:.06].CGColor,(id)[UIColor colorWithWhite:0 alpha:.14].CGColor,(id)[UIColor colorWithWhite:0 alpha:.92].CGColor] :
        @[(id)[UIColor colorWithWhite:0 alpha:.59].CGColor,(id)[UIColor colorWithWhite:0 alpha:.7].CGColor,(id)[UIColor colorWithWhite:0 alpha:.85].CGColor];
    self.shade.locations=home ? @[@0,@.48,@1] : @[@0,@.55,@1];
    [self setNeedsLayout];
}
- (void)layoutSubviews {
    [super layoutSubviews]; self.artFill.frame=self.bounds; self.art.frame=self.bounds; self.shade.frame=self.bounds;
    if([self.theme isEqualToString:@"home"] && self.art.image) {
        CGRect area=UIEdgeInsetsInsetRect(self.bounds,UIEdgeInsetsMake(0,self.safeAreaInsets.left,0,self.safeAreaInsets.right));
        CGSize size=self.art.image.size; if(CGRectGetWidth(area)<=0 || CGRectGetHeight(area)<=0) return;
        CGFloat scale=MIN(CGRectGetWidth(area)/size.width,CGRectGetHeight(area)/size.height);
        self.art.frame=CGRectMake(CGRectGetMidX(area)-size.width*scale/2,CGRectGetMidY(area)-size.height*scale/2,size.width*scale,size.height*scale);
        BOOL horizontal=CGRectGetWidth(self.art.frame)<CGRectGetWidth(self.bounds)-1;
        [CATransaction begin]; [CATransaction setDisableActions:YES];
        self.artMask.frame=self.art.bounds;
        self.artMask.startPoint=horizontal?CGPointMake(0,.5):CGPointMake(.5,0);
        self.artMask.endPoint=horizontal?CGPointMake(1,.5):CGPointMake(.5,1);
        self.artMask.colors=@[(id)UIColor.clearColor.CGColor,(id)UIColor.blackColor.CGColor,(id)UIColor.blackColor.CGColor,(id)UIColor.clearColor.CGColor];
        self.artMask.locations=@[@0,@.055,@.945,@1]; [CATransaction commit];
    }
}
@end

@interface MegabonkButton : UIButton
@property(nonatomic,strong) UIColor *normalFill;
@property(nonatomic,strong) UIColor *edge;
@property(nonatomic,strong) CAGradientLayer *plate;
@property(nonatomic,strong) CAShapeLayer *outline;
@property(nonatomic,strong) CAShapeLayer *plateMask;
@end
@implementation MegabonkButton
- (void)layoutSubviews {
    [super layoutSubviews];
    if(!self.plate) {
        self.plate=[CAGradientLayer layer]; self.plate.startPoint=CGPointMake(.5,0); self.plate.endPoint=CGPointMake(.5,1);
        self.plateMask=[CAShapeLayer layer]; self.plate.mask=self.plateMask; [self.layer insertSublayer:self.plate atIndex:0];
        self.outline=[CAShapeLayer layer]; self.outline.fillColor=UIColor.clearColor.CGColor; self.outline.lineWidth=1.4; [self.layer insertSublayer:self.outline above:self.plate];
        self.layer.borderWidth=0; self.backgroundColor=UIColor.clearColor;
    }
    CGRect r=CGRectInset(self.bounds,1,1); CGFloat c=MIN(8,CGRectGetHeight(r)/4);
    UIBezierPath *shape=[UIBezierPath bezierPath]; [shape moveToPoint:CGPointMake(CGRectGetMinX(r)+c,CGRectGetMinY(r))];
    [shape addLineToPoint:CGPointMake(CGRectGetMaxX(r)-c,CGRectGetMinY(r))]; [shape addLineToPoint:CGPointMake(CGRectGetMaxX(r),CGRectGetMinY(r)+c)];
    [shape addLineToPoint:CGPointMake(CGRectGetMaxX(r),CGRectGetMaxY(r)-c)]; [shape addLineToPoint:CGPointMake(CGRectGetMaxX(r)-c,CGRectGetMaxY(r))];
    [shape addLineToPoint:CGPointMake(CGRectGetMinX(r)+c,CGRectGetMaxY(r))]; [shape addLineToPoint:CGPointMake(CGRectGetMinX(r),CGRectGetMaxY(r)-c)];
    [shape addLineToPoint:CGPointMake(CGRectGetMinX(r),CGRectGetMinY(r)+c)]; [shape closePath];
    [CATransaction begin]; [CATransaction setDisableActions:YES]; self.plate.frame=self.bounds; self.plateMask.frame=self.bounds; self.plateMask.path=shape.CGPath; self.outline.frame=self.bounds; self.outline.path=shape.CGPath;
    self.outline.strokeColor=(self.highlighted?Accent():self.edge).CGColor;
    CGFloat red=0,green=0,blue=0,alpha=1; [self.normalFill getRed:&red green:&green blue:&blue alpha:&alpha];
    UIColor *top=[UIColor colorWithRed:MIN(1,red+.10) green:MIN(1,green+.075) blue:MIN(1,blue+.045) alpha:alpha];
    UIColor *bottom=[UIColor colorWithRed:red*.75 green:green*.75 blue:blue*.8 alpha:alpha];
    self.plate.colors=@[(id)top.CGColor,(id)bottom.CGColor]; [CATransaction commit];
}
- (void)setHighlighted:(BOOL)highlighted {
    [super setHighlighted:highlighted];
    self.outline.strokeColor=(highlighted?Accent():self.edge).CGColor;
    self.outline.shadowColor=Accent().CGColor; self.outline.shadowRadius=highlighted?5:0; self.outline.shadowOpacity=highlighted?.65:0; self.outline.shadowOffset=CGSizeZero;
    void (^change)(void)=^{ self.transform=highlighted?CGAffineTransformMakeScale(.98,.98):CGAffineTransformIdentity; };
    if (LauncherMotionReduced()) change(); else [UIView animateWithDuration:.12 animations:change];
}
@end
static MegabonkButton *ActionButton(NSString *title, UIColor *fill, NSString *glyph) {
    MegabonkButton *b=[[MegabonkButton alloc] initWithFrame:CGRectZero];
    b.normalFill=fill; b.edge=[Accent() colorWithAlphaComponent:.65]; b.backgroundColor=fill;
    b.layer.cornerRadius=10; b.layer.borderWidth=1.3; b.layer.borderColor=b.edge.CGColor;
    [b setTitle:title forState:UIControlStateNormal]; [b setTitleColor:UIColor.whiteColor forState:UIControlStateNormal];
    [b setTitleColor:Muted() forState:UIControlStateDisabled]; b.titleLabel.font=[UIFont systemFontOfSize:17 weight:UIFontWeightSemibold];
    if(glyph.length) { UIImage *image=Glyph(glyph,Accent()); [b setImage:image forState:UIControlStateNormal]; b.imageEdgeInsets=UIEdgeInsetsMake(0,-8,0,4); }
    [b.heightAnchor constraintGreaterThanOrEqualToConstant:46].active=YES;
    return b;
}
@interface MegabonkToggle : UIControl
@property(nonatomic,assign,getter=isOn) BOOL on;
@property(nonatomic,strong) UIView *track;
@property(nonatomic,strong) UILabel *thumb;
- (void)setOn:(BOOL)on animated:(BOOL)animated;
@end
@implementation MegabonkToggle
- (instancetype)init {
    if((self=[super initWithFrame:CGRectMake(0,0,65,44)])) {
        self.track=[[UIView alloc] init]; self.track.layer.cornerRadius=14; self.track.layer.borderWidth=1;
        self.track.userInteractionEnabled=NO; [self addSubview:self.track];
        self.thumb=[[UILabel alloc] init]; self.thumb.font=[UIFont systemFontOfSize:15 weight:UIFontWeightBold]; self.thumb.textAlignment=NSTextAlignmentCenter; self.thumb.layer.cornerRadius=11; self.thumb.clipsToBounds=YES; self.thumb.userInteractionEnabled=NO;
        [self.track addSubview:self.thumb]; self.isAccessibilityElement=YES; self.accessibilityTraits=UIAccessibilityTraitButton;
        [self addTarget:self action:@selector(tap) forControlEvents:UIControlEventTouchUpInside]; [self setOn:NO animated:NO];
    } return self;
}
- (CGSize)intrinsicContentSize { return CGSizeMake(65,44); }
- (void)layoutSubviews { [super layoutSubviews]; self.track.frame=CGRectMake(4,8,57,28); self.thumb.frame=CGRectMake(self.on?32:3,3,22,22); }
- (void)setOn:(BOOL)value { [self setOn:value animated:NO]; }
- (void)setOn:(BOOL)value animated:(BOOL)animated {
    _on=value; self.accessibilityValue=value?@"On":@"Off";
    self.track.backgroundColor=value?[UIColor colorWithRed:.36 green:.22 blue:.09 alpha:1]:[UIColor colorWithWhite:.18 alpha:1];
    self.track.layer.borderColor=(value?Accent():Muted()).CGColor; self.thumb.backgroundColor=value?Accent():[UIColor colorWithWhite:.6 alpha:1];
    self.thumb.text=value?@"✓":@"×"; self.thumb.textColor=Ink();
    [self setNeedsLayout]; if(animated && !LauncherMotionReduced()) [UIView animateWithDuration:.16 animations:^{[self layoutIfNeeded];}]; else [self layoutIfNeeded];
}
- (void)tap { [self setOn:!self.on animated:YES]; [self sendActionsForControlEvents:UIControlEventValueChanged]; }
- (BOOL)accessibilityActivate { [self tap]; return YES; }
@end
static void SelectionFeedback(void) { if(LauncherHapticsEnabled()) [[[UISelectionFeedbackGenerator alloc] init] selectionChanged]; }
static void NativeNavigation(UINavigationController *nav) {
    UINavigationBarAppearance *a=[[UINavigationBarAppearance alloc] init]; [a configureWithTransparentBackground]; a.titleTextAttributes=@{NSForegroundColorAttributeName:UIColor.whiteColor};
    nav.navigationBar.standardAppearance=a; nav.navigationBar.scrollEdgeAppearance=a; nav.navigationBar.compactAppearance=a; nav.navigationBar.tintColor=Accent();
    nav.overrideUserInterfaceStyle=UIUserInterfaceStyleDark; nav.modalPresentationStyle=UIModalPresentationFullScreen;
    [nav setNavigationBarHidden:YES animated:NO];
}
static void ModernCell(UITableViewCell *cell, UIColor *color) {
    cell.backgroundColor=UIColor.clearColor;
    UIBackgroundConfiguration *bg=[UIBackgroundConfiguration clearConfiguration]; bg.backgroundColor=color; bg.cornerRadius=12;
    bg.backgroundInsets=NSDirectionalEdgeInsetsMake(2,0,2,0); bg.strokeColor=[Muted() colorWithAlphaComponent:.25]; bg.strokeWidth=1;
    cell.backgroundConfiguration=bg;
}

static NSArray<NSString *> *ProgressFiles(void) { return @[@"progression.json", @"stats.json"]; }

@class MegabonkLauncherSettings;
@class MegabonkModsController;
typedef NS_ENUM(NSInteger, MegabonkPickerPurpose) { PickerNone, PickerSkin, PickerRestore, PickerExport, PickerGameplay };
@interface MegabonkSkinPicker : NSObject<UIDocumentPickerDelegate>
@property(nonatomic,strong) UIButton *button;
@property(nonatomic,strong) UIButton *playButton;
@property(nonatomic,strong) UIButton *vanillaButton;
@property(nonatomic,weak) MegabonkModsController *manager;
@property(nonatomic,assign) BOOL gameplayChanged;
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
- (void)openGameplayMods;
- (NSArray<NSDictionary *> *)packages:(BOOL)gameplay;
- (BOOL)savePackageDetails:(NSString *)name gameplay:(BOOL)gameplay title:(NSString *)title note:(NSString *)note;
- (void)exportPackage:(NSString *)name gameplay:(BOOL)gameplay;
- (NSString *)modStorageSummary;
- (BOOL)setPackage:(NSString *)name gameplay:(BOOL)gameplay enabled:(BOOL)enabled;
- (BOOL)deletePackage:(NSString *)name gameplay:(BOOL)gameplay;
- (BOOL)disablePackages:(BOOL)gameplay;
- (void)pickMod:(BOOL)gameplay;
- (BOOL)vanillaPending;
- (BOOL)vanillaActive;
- (void)requestVanilla;
- (NSArray<NSString *> *)selectedNames:(NSURL *)folder file:(NSString *)filename;
- (BOOL)writeNames:(NSArray<NSString *> *)names folder:(NSURL *)folder file:(NSString *)filename;
- (NSURL *)modsFolder:(NSError **)error;
- (NSURL *)gameplayModsFolder;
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

static UIButton *CompactButton(NSString *title) {
    UIButton *b=[UIButton buttonWithType:UIButtonTypeSystem];
    [b setTitle:title forState:UIControlStateNormal]; [b setTitleColor:Accent() forState:UIControlStateNormal];
    b.titleLabel.font=[UIFont systemFontOfSize:14 weight:UIFontWeightSemibold];
    b.backgroundColor=Panel(); b.layer.cornerRadius=8; b.layer.borderWidth=1; b.layer.borderColor=[Accent() colorWithAlphaComponent:.55].CGColor;
    [b.heightAnchor constraintEqualToConstant:44].active=YES;
    return b;
}
static UIScrollView *PanelScroll(UIView *panel, UIStackView *stack) {
    UIScrollView *scroll=[[UIScrollView alloc] init];
    scroll.translatesAutoresizingMaskIntoConstraints=NO; scroll.keyboardDismissMode=UIScrollViewKeyboardDismissModeOnDrag;
    [panel addSubview:scroll]; stack.translatesAutoresizingMaskIntoConstraints=NO; stack.axis=UILayoutConstraintAxisVertical; stack.spacing=8;
    [scroll addSubview:stack];
    [NSLayoutConstraint activateConstraints:@[
        [scroll.topAnchor constraintEqualToAnchor:panel.topAnchor constant:12],[scroll.bottomAnchor constraintEqualToAnchor:panel.bottomAnchor constant:-12],
        [scroll.leadingAnchor constraintEqualToAnchor:panel.leadingAnchor constant:16],[scroll.trailingAnchor constraintEqualToAnchor:panel.trailingAnchor constant:-16],
        [stack.topAnchor constraintEqualToAnchor:scroll.contentLayoutGuide.topAnchor],[stack.bottomAnchor constraintEqualToAnchor:scroll.contentLayoutGuide.bottomAnchor],
        [stack.leadingAnchor constraintEqualToAnchor:scroll.contentLayoutGuide.leadingAnchor],[stack.trailingAnchor constraintEqualToAnchor:scroll.contentLayoutGuide.trailingAnchor],
        [stack.widthAnchor constraintEqualToAnchor:scroll.frameLayoutGuide.widthAnchor]
    ]]; return scroll;
}
@interface MegabonkPanelController : UIViewController
@property(nonatomic,strong) UIStackView *stack;
@property(nonatomic,strong) UIView *panel;
- (instancetype)initWithHeading:(NSString *)heading;
- (void)closePanel;
@end
@implementation MegabonkPanelController {
    NSString *_heading;
}
- (instancetype)initWithHeading:(NSString *)heading {
    if((self=[super init])) { _heading=[heading copy]; self.modalPresentationStyle=UIModalPresentationOverFullScreen; self.modalTransitionStyle=UIModalTransitionStyleCrossDissolve; self.overrideUserInterfaceStyle=UIUserInterfaceStyleDark; }
    return self;
}
- (void)viewDidLoad {
    [super viewDidLoad]; self.view.backgroundColor=[UIColor colorWithWhite:0 alpha:.72];
    self.panel=[[UIView alloc] init]; self.panel.translatesAutoresizingMaskIntoConstraints=NO; self.panel.backgroundColor=[UIColor colorWithRed:.12 green:.15 blue:.15 alpha:1]; self.panel.layer.cornerRadius=14; self.panel.clipsToBounds=YES;
    [self.view addSubview:self.panel]; UILayoutGuide *g=self.view.safeAreaLayoutGuide;
    NSLayoutConstraint *w=[self.panel.widthAnchor constraintEqualToAnchor:g.widthAnchor constant:-24]; w.priority=UILayoutPriorityDefaultHigh;
    NSLayoutConstraint *h=[self.panel.heightAnchor constraintEqualToConstant:355]; h.priority=UILayoutPriorityDefaultHigh;
    NSLayoutConstraint *center=[self.panel.centerYAnchor constraintEqualToAnchor:g.centerYAnchor]; center.priority=UILayoutPriorityDefaultLow;
    [NSLayoutConstraint activateConstraints:@[w,h,center,
        [self.panel.centerXAnchor constraintEqualToAnchor:g.centerXAnchor],[self.panel.leadingAnchor constraintGreaterThanOrEqualToAnchor:g.leadingAnchor constant:12],
        [self.panel.trailingAnchor constraintLessThanOrEqualToAnchor:g.trailingAnchor constant:-12],[self.panel.widthAnchor constraintLessThanOrEqualToConstant:620],
        [self.panel.topAnchor constraintGreaterThanOrEqualToAnchor:g.topAnchor constant:6],[self.panel.bottomAnchor constraintLessThanOrEqualToAnchor:g.bottomAnchor constant:-6],
        [self.panel.bottomAnchor constraintLessThanOrEqualToAnchor:self.view.keyboardLayoutGuide.topAnchor constant:-4],
        [self.panel.heightAnchor constraintGreaterThanOrEqualToConstant:40]
    ]];
    UILabel *heading=Text(_heading,21,UIFontWeightBold,UIColor.whiteColor); heading.numberOfLines=1;
    UIButton *close=CompactButton(@"Close"); [close.widthAnchor constraintEqualToConstant:72].active=YES;
    [close addTarget:self action:@selector(closePanel) forControlEvents:UIControlEventTouchUpInside];
    UIView *spacer=[[UIView alloc] init];
    [heading setContentHuggingPriority:UILayoutPriorityRequired forAxis:UILayoutConstraintAxisHorizontal];
    UIStackView *header=[[UIStackView alloc] initWithArrangedSubviews:@[heading,spacer,close]]; header.alignment=UIStackViewAlignmentCenter; header.spacing=8;
    self.stack=[[UIStackView alloc] initWithArrangedSubviews:@[header]]; PanelScroll(self.panel,self.stack);
}
- (void)closePanel { [self.view endEditing:YES]; [self dismissViewControllerAnimated:!LauncherMotionReduced() completion:nil]; }
@end
static UITextField *LauncherField(NSString *placeholder) {
    UITextField *field=[[UITextField alloc] init]; field.placeholder=placeholder;
    field.attributedPlaceholder=[[NSAttributedString alloc] initWithString:placeholder attributes:@{NSForegroundColorAttributeName:Muted()}];
    field.textColor=UIColor.whiteColor; field.font=[UIFont systemFontOfSize:14]; field.clearButtonMode=UITextFieldViewModeWhileEditing;
    field.backgroundColor=[UIColor colorWithRed:.16 green:.20 blue:.20 alpha:.96]; field.layer.cornerRadius=8; field.layer.borderWidth=1; field.layer.borderColor=[Muted() colorWithAlphaComponent:.25].CGColor;
    UIView *padding=[[UIView alloc] initWithFrame:CGRectMake(0,0,12,1)]; field.leftView=padding; field.leftViewMode=UITextFieldViewModeAlways;
    return field;
}
@interface MegabonkModCell : UITableViewCell
@property(nonatomic,strong) MegabonkToggle *modToggle;
@property(nonatomic,strong) UIButton *trash;
@property(nonatomic,copy) NSString *representedName;
@property(nonatomic,assign) BOOL gameplay;
@end
@implementation MegabonkModCell
- (instancetype)initWithStyle:(UITableViewCellStyle)style reuseIdentifier:(NSString *)reuseIdentifier {
    if((self=[super initWithStyle:UITableViewCellStyleSubtitle reuseIdentifier:reuseIdentifier])) {
        ModernCell(self,Panel()); self.selectionStyle=UITableViewCellSelectionStyleNone;
        self.textLabel.textColor=UIColor.whiteColor; self.textLabel.font=[UIFont systemFontOfSize:15 weight:UIFontWeightSemibold]; self.textLabel.lineBreakMode=NSLineBreakByTruncatingTail;
        self.detailTextLabel.textColor=Muted(); self.detailTextLabel.font=[UIFont systemFontOfSize:11.5]; self.detailTextLabel.lineBreakMode=NSLineBreakByTruncatingTail;
        self.modToggle=[[MegabonkToggle alloc] init];
        self.trash=[UIButton buttonWithType:UIButtonTypeSystem]; [self.trash setImage:[UIImage systemImageNamed:@"trash"] forState:UIControlStateNormal]; self.trash.tintColor=[UIColor colorWithRed:.95 green:.61 blue:.45 alpha:1];
        [self.trash.widthAnchor constraintEqualToConstant:44].active=YES; [self.trash.heightAnchor constraintEqualToConstant:44].active=YES;
        UIStackView *accessory=[[UIStackView alloc] initWithArrangedSubviews:@[self.modToggle,self.trash]];
        accessory.spacing=5; accessory.alignment=UIStackViewAlignmentCenter; accessory.frame=CGRectMake(0,0,114,44); self.accessoryView=accessory;
    } return self;
}
- (void)prepareForReuse { [super prepareForReuse]; self.representedName=nil; }
@end
@interface MegabonkModsController : UIViewController<UITableViewDataSource,UITableViewDelegate,UITextFieldDelegate>
@property(nonatomic,weak) MegabonkSkinPicker *owner;
@property(nonatomic,strong) MegabonkLauncherBackdrop *backdrop;
@property(nonatomic,strong) UITableView *table;
@property(nonatomic,strong) UISegmentedControl *tabs;
@property(nonatomic,strong) UITextField *search;
@property(nonatomic,strong) UIButton *filterButton;
@property(nonatomic,strong) UIButton *sortButton;
@property(nonatomic,strong) UILabel *footer;
@property(nonatomic,strong) UILabel *toast;
@property(nonatomic,strong) NSArray<NSDictionary *> *allRows;
@property(nonatomic,strong) NSArray<NSDictionary *> *rows;
@property(nonatomic,assign) BOOL gameplay;
@property(nonatomic,assign) NSInteger filterMode;
@property(nonatomic,assign) NSInteger sortMode;
@property(nonatomic,assign) NSUInteger toastGeneration;
- (instancetype)initWithOwner:(MegabonkSkinPicker *)owner gameplay:(BOOL)gameplay;
- (void)reloadPackages;
- (void)showToast:(NSString *)message;
@end
@implementation MegabonkModsController
- (instancetype)initWithOwner:(MegabonkSkinPicker *)owner gameplay:(BOOL)gameplay {
    if((self=[super init])) { self.owner=owner; self.gameplay=gameplay; self.title=@"Mods"; self.rows=@[]; self.allRows=@[]; } return self;
}
- (void)loadView { self.backdrop=[[MegabonkLauncherBackdrop alloc] initWithFrame:CGRectZero]; self.view=self.backdrop; }
- (void)viewDidLoad {
    [super viewDidLoad];
    [self.backdrop setArtTheme:self.gameplay?@"gameplay":@"skins" animated:NO];
    self.tabs=[[UISegmentedControl alloc] initWithItems:@[@"Skins",@"Gameplay"]]; self.tabs.selectedSegmentIndex=self.gameplay?1:0;
    self.tabs.backgroundColor=Panel(); self.tabs.selectedSegmentTintColor=[UIColor colorWithRed:.43 green:.25 blue:.12 alpha:1];
    [self.tabs setTitleTextAttributes:@{NSForegroundColorAttributeName:UIColor.whiteColor} forState:UIControlStateNormal];
    [self.tabs addTarget:self action:@selector(changeTab) forControlEvents:UIControlEventValueChanged];
    [self.tabs.heightAnchor constraintEqualToConstant:40].active=YES;
    [self.tabs.widthAnchor constraintGreaterThanOrEqualToConstant:172].active=YES;
    UILabel *title=Text(@"Mods",20,UIFontWeightBold,UIColor.whiteColor); title.numberOfLines=1;
    UIButton *help=[UIButton buttonWithType:UIButtonTypeSystem]; [help setImage:[UIImage systemImageNamed:@"info.circle"] forState:UIControlStateNormal]; help.tintColor=Accent(); help.accessibilityLabel=@"Modding guide";
    [help.widthAnchor constraintEqualToConstant:44].active=YES; [help.heightAnchor constraintEqualToConstant:44].active=YES;
    [help addTarget:self action:@selector(openGuide) forControlEvents:UIControlEventTouchUpInside];
    UIStackView *leading=[[UIStackView alloc] initWithArrangedSubviews:@[title,help]]; leading.alignment=UIStackViewAlignmentCenter;
    UIButton *done=CompactButton(@"Done"); [done.widthAnchor constraintEqualToConstant:72].active=YES;
    [done addTarget:self action:@selector(done) forControlEvents:UIControlEventTouchUpInside];
    UIStackView *header=[[UIStackView alloc] initWithArrangedSubviews:@[leading,self.tabs,done]];
    header.alignment=UIStackViewAlignmentCenter; header.distribution=UIStackViewDistributionEqualSpacing; header.spacing=6;
    self.search=LauncherField(@"Search name or note"); self.search.delegate=self; self.search.returnKeyType=UIReturnKeySearch;
    [self.search addTarget:self action:@selector(searchChanged) forControlEvents:UIControlEventEditingChanged];
    [self.search.heightAnchor constraintEqualToConstant:44].active=YES; [self.search setContentCompressionResistancePriority:UILayoutPriorityDefaultLow forAxis:UILayoutConstraintAxisHorizontal];
    MegabonkButton *import=ActionButton(@"+ Import ZIP",Panel(),nil); import.titleLabel.font=[UIFont systemFontOfSize:14 weight:UIFontWeightSemibold]; [import addTarget:self action:@selector(pick) forControlEvents:UIControlEventTouchUpInside]; [import.widthAnchor constraintGreaterThanOrEqualToConstant:104].active=YES;
    self.filterButton=CompactButton(@"All ▾"); [self.filterButton.widthAnchor constraintGreaterThanOrEqualToConstant:76].active=YES;
    self.sortButton=CompactButton(@"Name ▾"); [self.sortButton.widthAnchor constraintGreaterThanOrEqualToConstant:86].active=YES;
    [self refreshMenus];
    UIStackView *tools=[[UIStackView alloc] initWithArrangedSubviews:@[import,self.search,self.filterButton,self.sortButton]]; tools.spacing=6; tools.alignment=UIStackViewAlignmentCenter;
    self.table=[[UITableView alloc] initWithFrame:CGRectZero style:UITableViewStylePlain]; self.table.backgroundColor=UIColor.clearColor; self.table.separatorStyle=UITableViewCellSeparatorStyleNone; self.table.dataSource=self; self.table.delegate=self; self.table.rowHeight=52;
    [self.table registerClass:MegabonkModCell.class forCellReuseIdentifier:@"LauncherMod"];
    self.table.keyboardDismissMode=UIScrollViewKeyboardDismissModeOnDrag; self.table.contentInsetAdjustmentBehavior=UIScrollViewContentInsetAdjustmentNever;
    self.footer=Text(@"",11.5,UIFontWeightMedium,UIColor.whiteColor); self.footer.numberOfLines=2;
    UIButton *disable=[UIButton buttonWithType:UIButtonTypeSystem]; [disable setTitle:@"Disable all" forState:UIControlStateNormal]; [disable setTitleColor:Accent() forState:UIControlStateNormal]; disable.titleLabel.font=[UIFont systemFontOfSize:13 weight:UIFontWeightSemibold]; [disable addTarget:self action:@selector(disableAll) forControlEvents:UIControlEventTouchUpInside]; [disable.widthAnchor constraintGreaterThanOrEqualToConstant:84].active=YES; [disable.heightAnchor constraintGreaterThanOrEqualToConstant:44].active=YES;
    UILabel *credit=Text(@"Art reference: TheGamer",9,UIFontWeightRegular,Muted()); credit.textAlignment=NSTextAlignmentRight; credit.hidden=!([[NSFileManager defaultManager] fileExistsAtPath:ArtworkPath(@"skins")] || [[NSFileManager defaultManager] fileExistsAtPath:ArtworkPath(@"gameplay")]);
    [credit setContentHuggingPriority:UILayoutPriorityRequired forAxis:UILayoutConstraintAxisHorizontal];
    UIStackView *foot=[[UIStackView alloc] initWithArrangedSubviews:@[self.footer,credit,disable]]; foot.alignment=UIStackViewAlignmentCenter; foot.spacing=8;
    self.toast=Text(@"",12,UIFontWeightSemibold,UIColor.whiteColor); self.toast.textAlignment=NSTextAlignmentCenter; self.toast.backgroundColor=[UIColor colorWithRed:.19 green:.27 blue:.16 alpha:.97]; self.toast.layer.cornerRadius=8; self.toast.clipsToBounds=YES; self.toast.hidden=YES; self.toast.userInteractionEnabled=NO; self.toast.translatesAutoresizingMaskIntoConstraints=NO;
    UIStackView *content=[[UIStackView alloc] initWithArrangedSubviews:@[header,tools,self.table,foot]];
    content.translatesAutoresizingMaskIntoConstraints=NO; content.axis=UILayoutConstraintAxisVertical; content.spacing=4; [self.view addSubview:content];
    [self.view addSubview:self.toast];
    UILayoutGuide *g=self.view.safeAreaLayoutGuide;
    [NSLayoutConstraint activateConstraints:@[[content.topAnchor constraintEqualToAnchor:g.topAnchor constant:5],[content.leadingAnchor constraintGreaterThanOrEqualToAnchor:g.leadingAnchor constant:16],[content.trailingAnchor constraintLessThanOrEqualToAnchor:g.trailingAnchor constant:-16],[content.centerXAnchor constraintEqualToAnchor:g.centerXAnchor],[content.widthAnchor constraintLessThanOrEqualToConstant:900],[content.bottomAnchor constraintEqualToAnchor:g.bottomAnchor constant:-4],
        [self.toast.centerXAnchor constraintEqualToAnchor:g.centerXAnchor],[self.toast.bottomAnchor constraintEqualToAnchor:foot.topAnchor constant:-4],
        [self.toast.widthAnchor constraintLessThanOrEqualToAnchor:content.widthAnchor],[self.toast.widthAnchor constraintGreaterThanOrEqualToConstant:250],
        [self.toast.heightAnchor constraintGreaterThanOrEqualToConstant:32]]];
    NSLayoutConstraint *w=[content.widthAnchor constraintEqualToAnchor:g.widthAnchor constant:-32]; w.priority=UILayoutPriorityDefaultHigh; w.active=YES;
    NSLayoutConstraint *tw=[self.toast.widthAnchor constraintEqualToConstant:332]; tw.priority=UILayoutPriorityDefaultHigh; tw.active=YES;
    [self.table setContentHuggingPriority:UILayoutPriorityDefaultLow forAxis:UILayoutConstraintAxisVertical];
    [self.table setContentCompressionResistancePriority:UILayoutPriorityDefaultLow forAxis:UILayoutConstraintAxisVertical];
    [self reloadPackages];
}
- (void)viewWillAppear:(BOOL)animated { [super viewWillAppear:animated]; [self reloadPackages]; }
- (void)viewDidLayoutSubviews { [super viewDidLayoutSubviews]; BOOL tall=CGRectGetHeight(self.view.bounds)>500; CGFloat h=tall?64:52; if(self.table.rowHeight!=h) self.table.rowHeight=h; }
- (void)done { [self.view endEditing:YES]; [self dismissViewControllerAnimated:!LauncherMotionReduced() completion:nil]; }
- (void)changeTab { self.gameplay=self.tabs.selectedSegmentIndex==1; self.filterMode=0; [self refreshMenus]; [self.backdrop setArtTheme:self.gameplay?@"gameplay":@"skins" animated:YES]; [self reloadPackages]; SelectionFeedback(); }
- (BOOL)textFieldShouldReturn:(UITextField *)field { [field resignFirstResponder]; return YES; }
- (void)searchChanged { [self applyListFilter]; }
- (void)pick { [self.view endEditing:YES]; [self.owner pickMod:self.gameplay]; }
- (void)refreshMenus {
    NSArray *filters=@[@"All",@"Enabled",@"Disabled"]; NSArray *sorts=@[@"Name",@"Newest",@"Size"];
    [self.filterButton setTitle:[filters[self.filterMode] stringByAppendingString:@" ▾"] forState:UIControlStateNormal];
    [self.sortButton setTitle:[sorts[self.sortMode] stringByAppendingString:@" ▾"] forState:UIControlStateNormal];
    __weak MegabonkModsController *weakSelf=self;
    NSMutableArray *filterActions=[NSMutableArray array], *sortActions=[NSMutableArray array];
    for(NSInteger i=0;i<3;i++) {
        UIAction *filter=[UIAction actionWithTitle:filters[i] image:nil identifier:nil handler:^(__unused UIAction *action){ MegabonkModsController *strong=weakSelf; if(!strong) return; strong.filterMode=i; [strong refreshMenus]; [strong applyListFilter]; }];
        filter.state=self.filterMode==i?UIMenuElementStateOn:UIMenuElementStateOff; [filterActions addObject:filter];
        UIAction *sort=[UIAction actionWithTitle:sorts[i] image:nil identifier:nil handler:^(__unused UIAction *action){ MegabonkModsController *strong=weakSelf; if(!strong) return; strong.sortMode=i; [strong refreshMenus]; [strong applyListFilter]; }];
        sort.state=self.sortMode==i?UIMenuElementStateOn:UIMenuElementStateOff; [sortActions addObject:sort];
    }
    self.filterButton.menu=[UIMenu menuWithTitle:@"Filter mods" children:filterActions]; self.filterButton.showsMenuAsPrimaryAction=YES;
    self.sortButton.menu=[UIMenu menuWithTitle:@"Sort mods" children:sortActions]; self.sortButton.showsMenuAsPrimaryAction=YES;
}
- (void)reloadPackages {
    self.allRows=[self.owner packages:self.gameplay]?:@[];
    [self applyListFilter];
}
- (void)updateFooter {
    NSUInteger count=0; for(NSDictionary *row in self.allRows) if([row[@"enabled"] boolValue]) count++;
    self.footer.text=self.gameplay?[NSString stringWithFormat:@"%lu of 4 enabled · Restart to apply · No ranked scores",(unsigned long)count]:[NSString stringWithFormat:@"%lu of 3 skins enabled · One per character",(unsigned long)count];
}
- (void)applyListFilter {
    NSString *q=[self.search.text stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet]?:@"";
    NSMutableArray *visible=[NSMutableArray array];
    for(NSDictionary *row in self.allRows) {
        BOOL on=[row[@"enabled"] boolValue];
        if((self.filterMode==1&&!on)||(self.filterMode==2&&on)) continue;
        if(!q.length || [row[@"title"] localizedCaseInsensitiveContainsString:q] || [row[@"note"] localizedCaseInsensitiveContainsString:q]) [visible addObject:row];
    }
    NSInteger sort=self.sortMode;
    [visible sortUsingComparator:^NSComparisonResult(NSDictionary *a,NSDictionary *b) {
        NSComparisonResult order=NSOrderedSame;
        if(sort==1) order=[b[@"date"] compare:a[@"date"]];
        else if(sort==2) order=[b[@"bytes"] compare:a[@"bytes"]];
        if(order==NSOrderedSame) order=[a[@"title"] localizedStandardCompare:b[@"title"]];
        return order==NSOrderedSame?[a[@"name"] compare:b[@"name"]]:order;
    }];
    self.rows=visible; [self updateFooter]; [self.table reloadData];
    if(!visible.count) { UILabel *empty=Text(self.allRows.count?@"No matching mods.":@"No packages installed. Import a converted ZIP from Files.",14,UIFontWeightMedium,Muted()); empty.textAlignment=NSTextAlignmentCenter; self.table.backgroundView=empty; }
    else self.table.backgroundView=nil;
}
- (NSInteger)tableView:(UITableView *)table numberOfRowsInSection:(NSInteger)section { return self.rows.count; }
- (UITableViewCell *)tableView:(UITableView *)table cellForRowAtIndexPath:(NSIndexPath *)path {
    MegabonkModCell *cell=(MegabonkModCell *)[table dequeueReusableCellWithIdentifier:@"LauncherMod" forIndexPath:path];
    NSDictionary *row=self.rows[path.row]; cell.representedName=row[@"name"]; cell.gameplay=self.gameplay;
    cell.textLabel.text=row[@"title"];
    NSString *meta=[NSString stringWithFormat:@"%@ · %@",self.gameplay?@"Gameplay":@"Skin",row[@"size"]];
    if([row[@"note"] length]) meta=[meta stringByAppendingFormat:@" · %@",row[@"note"]];
    cell.detailTextLabel.text=meta; cell.imageView.image=Glyph(self.gameplay?@"sword":@"chest",Accent());
    cell.modToggle.on=[row[@"enabled"] boolValue]; cell.modToggle.accessibilityLabel=[NSString stringWithFormat:@"Enable %@",row[@"title"]];
    cell.trash.accessibilityLabel=[NSString stringWithFormat:@"Delete %@",row[@"title"]];
    // Reused cells never retain an action associated with another filename.
    [cell.modToggle removeTarget:self action:@selector(toggleMod:) forControlEvents:UIControlEventValueChanged];
    [cell.modToggle addTarget:self action:@selector(toggleMod:) forControlEvents:UIControlEventValueChanged];
    [cell.trash removeTarget:self action:@selector(deleteMod:) forControlEvents:UIControlEventTouchUpInside];
    [cell.trash addTarget:self action:@selector(deleteMod:) forControlEvents:UIControlEventTouchUpInside]; return cell;
}
- (MegabonkModCell *)cellForControl:(UIView *)control {
    UIView *view=control; while(view && ![view isKindOfClass:MegabonkModCell.class]) view=view.superview;
    return (MegabonkModCell *)view;
}
- (NSDictionary *)cachedRow:(NSString *)name {
    for(NSDictionary *row in self.allRows) if([row[@"name"] isEqualToString:name]) return row; return nil;
}
- (void)toggleMod:(MegabonkToggle *)sender {
    MegabonkModCell *cell=[self cellForControl:sender]; NSString *name=cell.representedName;
    if(!name || cell.gameplay!=self.gameplay) return;
    NSDictionary *row=[self cachedRow:name]; if(!row) return;
    BOOL on=sender.on;
    if(![self.owner setPackage:name gameplay:self.gameplay enabled:on]) {
        [sender setOn:[row[@"enabled"] boolValue] animated:YES];
        [self.owner message:self.gameplay?@"Enable up to four gameplay packages. Check that the file exists.":@"Enable up to three skins. Check that the file exists."]; return;
    }
    NSMutableDictionary *changed=[row mutableCopy]; changed[@"enabled"]=@(on);
    NSMutableArray *all=[self.allRows mutableCopy]; NSUInteger i=[all indexOfObjectIdenticalTo:row]; if(i!=NSNotFound) all[i]=changed; self.allRows=all;
    if(self.filterMode) [self applyListFilter]; // only reload if the active filter changes row membership
    else {
        NSMutableArray *visible=[self.rows mutableCopy]; NSUInteger j=[visible indexOfObjectIdenticalTo:row]; if(j!=NSNotFound) visible[j]=changed; self.rows=visible;
        [self updateFooter];
    }
    SelectionFeedback(); if(self.gameplay) [self showToast:@"Choice saved · Restart to apply"];
}
- (void)deleteMod:(UIButton *)sender {
    MegabonkModCell *cell=[self cellForControl:sender]; NSString *name=cell.representedName; BOOL gameplay=cell.gameplay;
    if(!name || gameplay!=self.gameplay) return; NSDictionary *row=[self cachedRow:name]; if(!row) return;
    UIAlertController *alert=[UIAlertController alertControllerWithTitle:@"Delete installed mod?" message:[NSString stringWithFormat:@"%@ will be disabled and its imported ZIP removed. Your original ZIP and saves are not deleted.",row[@"title"]] preferredStyle:UIAlertControllerStyleAlert];
    [alert addAction:[UIAlertAction actionWithTitle:@"Cancel" style:UIAlertActionStyleCancel handler:nil]];
    __weak MegabonkModsController *weakSelf=self;
    [alert addAction:[UIAlertAction actionWithTitle:@"Delete" style:UIAlertActionStyleDestructive handler:^(__unused UIAlertAction *action) {
        MegabonkModsController *strong=weakSelf; if(!strong) return;
        if([strong.owner deletePackage:name gameplay:gameplay]) [strong showToast:gameplay?@"Removed · Restart to apply":@"Mod removed"];
        else [strong.owner message:@"Could not delete the mod. Check installed files."];
        [strong reloadPackages];
    }]];
    [self presentViewController:alert animated:!LauncherMotionReduced() completion:nil];
}
- (void)tableView:(UITableView *)table didSelectRowAtIndexPath:(NSIndexPath *)path {
    [table deselectRowAtIndexPath:path animated:NO]; if(path.row>=self.rows.count) return;
    [self.view endEditing:YES]; [self openDetails:self.rows[path.row]];
}
- (void)openDetails:(NSDictionary *)row {
    NSString *name=row[@"name"]; BOOL gameplay=self.gameplay;
    MegabonkPanelController *panel=[[MegabonkPanelController alloc] initWithHeading:@"Mod details"]; [panel loadViewIfNeeded];
    UILabel *type=Text([NSString stringWithFormat:@"%@ · %@",gameplay?@"Gameplay mod":@"Skin mod",[row[@"enabled"] boolValue]?@"Enabled":@"Disabled"],13,UIFontWeightSemibold,Accent());
    [panel.stack addArrangedSubview:type];
    [panel.stack addArrangedSubview:Text(@"Display name",12,UIFontWeightSemibold,Muted())];
    UITextField *title=LauncherField([row[@"original"] stringByDeletingPathExtension]); title.text=row[@"customTitle"]; [title.heightAnchor constraintEqualToConstant:40].active=YES; [panel.stack addArrangedSubview:title];
    [panel.stack addArrangedSubview:Text(@"Personal note",12,UIFontWeightSemibold,Muted())];
    UITextView *note=[[UITextView alloc] init]; note.text=row[@"note"]; note.font=[UIFont systemFontOfSize:14]; note.textColor=UIColor.whiteColor; note.backgroundColor=[UIColor colorWithRed:.16 green:.20 blue:.20 alpha:1]; note.layer.cornerRadius=8; note.layer.borderWidth=1; note.layer.borderColor=[Muted() colorWithAlphaComponent:.25].CGColor;
    [note.heightAnchor constraintEqualToConstant:56].active=YES; [panel.stack addArrangedSubview:note];
    NSString *date=[NSDateFormatter localizedStringFromDate:row[@"date"] dateStyle:NSDateFormatterMediumStyle timeStyle:NSDateFormatterNoStyle];
    UILabel *meta=Text([NSString stringWithFormat:@"Original ZIP: %@\nSize: %@ · %@: %@",row[@"original"],row[@"size"],[row[@"dateKnown"] boolValue]?@"Imported":@"File date",date],11.5,UIFontWeightRegular,Muted());
    [panel.stack addArrangedSubview:meta];
    UIButton *exportButton=CompactButton(@"Export ZIP"), *reset=CompactButton(@"Reset name");
    MegabonkButton *save=ActionButton(@"Save changes",[UIColor colorWithRed:.57 green:.28 blue:.12 alpha:1],nil);
    save.titleLabel.font=[UIFont systemFontOfSize:14 weight:UIFontWeightSemibold];
    __weak MegabonkModsController *weakSelf=self; __weak MegabonkPanelController *weakPanel=panel;
    [exportButton addAction:[UIAction actionWithHandler:^(__unused UIAction *a){ [weakPanel.view endEditing:YES]; [weakSelf.owner exportPackage:name gameplay:gameplay]; }] forControlEvents:UIControlEventTouchUpInside];
    [reset addAction:[UIAction actionWithHandler:^(__unused UIAction *a){ title.text=@""; }] forControlEvents:UIControlEventTouchUpInside];
    [save addAction:[UIAction actionWithHandler:^(__unused UIAction *a){
        MegabonkModsController *strong=weakSelf; if(!strong) return;
        if(title.text.length>72 || note.text.length>240) { [strong.owner message:@"Display name: up to 72 characters. Note: up to 240 characters."]; return; }
        if(![strong.owner savePackageDetails:name gameplay:gameplay title:title.text?:@"" note:note.text?:@""]) { [strong.owner message:@"Could not save mod details."]; return; }
        [weakPanel.view endEditing:YES]; [weakPanel dismissViewControllerAnimated:!LauncherMotionReduced() completion:^{ [strong reloadPackages]; [strong showToast:@"Mod details saved"]; }];
    }] forControlEvents:UIControlEventTouchUpInside];
    UIStackView *actions=[[UIStackView alloc] initWithArrangedSubviews:@[exportButton,reset,save]]; actions.distribution=UIStackViewDistributionFillEqually; actions.alignment=UIStackViewAlignmentCenter; actions.spacing=7; [panel.stack addArrangedSubview:actions];
    [self presentViewController:panel animated:!LauncherMotionReduced() completion:nil];
}
- (void)openGuide {
    [self.view endEditing:YES]; MegabonkPanelController *panel=[[MegabonkPanelController alloc] initWithHeading:@"Modding guide"]; [panel loadViewIfNeeded];
    NSArray *headings=@[@"Skins",@"Gameplay mods",@"Converting PC mods"];
    NSArray *descriptions=@[@"Import a converted skin ZIP. Enable up to three, one per character. Appearance only; original stats and weapons remain unchanged.",@"Import compatible iOS content or Lua ZIPs. Enable up to four. Restart after changes; ranked score submission is disabled.",@"Convert supported PC mod ZIPs first. Windows DLLs and unsupported mod types are not compatible."];
    for(NSUInteger i=0;i<headings.count;i++) { [panel.stack addArrangedSubview:Text(headings[i],15,UIFontWeightSemibold,Accent())]; [panel.stack addArrangedSubview:Text(descriptions[i],12,UIFontWeightRegular,Muted())]; }
    UIButton *guide=CompactButton(@"Converter guide"); [guide addAction:[UIAction actionWithHandler:^(__unused UIAction *a){
        [UIApplication.sharedApplication openURL:[NSURL URLWithString:@"https://github.com/alfaizusman/megabonk-ios#readme"] options:@{} completionHandler:nil];
    }] forControlEvents:UIControlEventTouchUpInside];
    MegabonkButton *ok=ActionButton(@"Got it",[UIColor colorWithRed:.57 green:.28 blue:.12 alpha:1],nil); [ok addTarget:panel action:@selector(closePanel) forControlEvents:UIControlEventTouchUpInside];
    UIStackView *actions=[[UIStackView alloc] initWithArrangedSubviews:@[guide,ok]]; actions.spacing=8; actions.alignment=UIStackViewAlignmentCenter; actions.distribution=UIStackViewDistributionFillEqually; [panel.stack addArrangedSubview:actions];
    [self presentViewController:panel animated:!LauncherMotionReduced() completion:nil];
}
- (void)disableAll {
    if([self.owner disablePackages:self.gameplay]) { [self showToast:self.gameplay?@"Disabled · Restart to apply":@"All skins disabled"]; [self reloadPackages]; SelectionFeedback(); }
    else [self.owner message:@"Could not save mod choices."];
}
- (void)showToast:(NSString *)message {
    self.toast.text=message; self.toast.hidden=NO; NSUInteger generation=++self.toastGeneration;
    [self.toast.layer removeAllAnimations]; self.toast.alpha=1;
    if(!LauncherMotionReduced()) { self.toast.alpha=0; [UIView animateWithDuration:.16 animations:^{self.toast.alpha=1;}]; }
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,(int64_t)(2.5*NSEC_PER_SEC)),dispatch_get_main_queue(),^{
        if(generation!=self.toastGeneration) return;
        if(LauncherMotionReduced()) self.toast.hidden=YES;
        else [UIView animateWithDuration:.16 animations:^{self.toast.alpha=0;} completion:^(__unused BOOL finished){ if(generation==self.toastGeneration) { self.toast.hidden=YES; self.toast.alpha=1; } }];
    });
}
@end

@interface MegabonkLauncherSettings : UIViewController<UITextFieldDelegate,UITableViewDataSource,UITableViewDelegate>
@property(nonatomic,strong) UITableView *tableView;
@property(nonatomic,strong) UITextField *nameField;
@property(nonatomic,strong) MegabonkToggle *submitSwitch;
@property(nonatomic,strong) MegabonkToggle *motionSwitch;
@property(nonatomic,strong) MegabonkToggle *hapticsSwitch;
@property(nonatomic,copy) NSString *storageSummary;
@property(nonatomic,weak) MegabonkSkinPicker *owner;
@end
@implementation MegabonkLauncherSettings
- (instancetype)initWithOwner:(MegabonkSkinPicker *)owner {
    if ((self = [super init])) {
        self.owner = owner; self.title = @"Settings"; self.overrideUserInterfaceStyle = UIUserInterfaceStyleDark;
    }
    return self;
}
- (void)loadView {
    MegabonkLauncherBackdrop *backdrop=[[MegabonkLauncherBackdrop alloc] initWithFrame:CGRectZero];
    [backdrop setArtTheme:@"settings" animated:NO]; self.view=backdrop;
}
- (void)viewDidLoad {
    [super viewDidLoad];
    UILabel *title=Text(@"Settings",20,UIFontWeightBold,UIColor.whiteColor); title.numberOfLines=1;
    UIButton *done=CompactButton(@"Done"); [done.widthAnchor constraintEqualToConstant:72].active=YES;
    [done addTarget:self action:@selector(done) forControlEvents:UIControlEventTouchUpInside];
    UIView *space=[[UIView alloc] init]; [title setContentHuggingPriority:UILayoutPriorityRequired forAxis:UILayoutConstraintAxisHorizontal];
    UIStackView *header=[[UIStackView alloc] initWithArrangedSubviews:@[title,space,done]]; header.alignment=UIStackViewAlignmentCenter;
    self.tableView=[[UITableView alloc] initWithFrame:CGRectZero style:UITableViewStyleGrouped];
    self.tableView.dataSource=self; self.tableView.delegate=self; self.tableView.backgroundColor=UIColor.clearColor;
    self.tableView.separatorStyle=UITableViewCellSeparatorStyleNone; self.tableView.keyboardDismissMode=UIScrollViewKeyboardDismissModeOnDrag;
    self.tableView.contentInsetAdjustmentBehavior=UIScrollViewContentInsetAdjustmentNever; self.tableView.sectionHeaderTopPadding=0;
    self.tableView.rowHeight=48; self.tableView.estimatedRowHeight=0;
    self.tableView.sectionHeaderHeight=22; self.tableView.estimatedSectionHeaderHeight=0; self.tableView.estimatedSectionFooterHeight=32;
    UIStackView *body=[[UIStackView alloc] initWithArrangedSubviews:@[header,self.tableView]];
    body.translatesAutoresizingMaskIntoConstraints=NO; body.axis=UILayoutConstraintAxisVertical; body.spacing=5; [self.view addSubview:body];
    UILayoutGuide *g=self.view.safeAreaLayoutGuide;
    [NSLayoutConstraint activateConstraints:@[[body.topAnchor constraintEqualToAnchor:g.topAnchor constant:5],[body.bottomAnchor constraintLessThanOrEqualToAnchor:g.bottomAnchor constant:-4],
        [body.bottomAnchor constraintLessThanOrEqualToAnchor:self.view.keyboardLayoutGuide.topAnchor constant:-2],
        [body.leadingAnchor constraintGreaterThanOrEqualToAnchor:g.leadingAnchor constant:16],[body.trailingAnchor constraintLessThanOrEqualToAnchor:g.trailingAnchor constant:-16],
        [body.centerXAnchor constraintEqualToAnchor:g.centerXAnchor],[body.widthAnchor constraintLessThanOrEqualToConstant:900]]];
    NSLayoutConstraint *w=[body.widthAnchor constraintEqualToAnchor:g.widthAnchor constant:-32]; w.priority=UILayoutPriorityDefaultHigh; w.active=YES;
    NSLayoutConstraint *bottom=[body.bottomAnchor constraintEqualToAnchor:g.bottomAnchor constant:-4]; bottom.priority=UILayoutPriorityDefaultHigh; bottom.active=YES;
    [self.tableView setContentCompressionResistancePriority:UILayoutPriorityDefaultLow forAxis:UILayoutConstraintAxisVertical];
    NSDictionary *s = [self.owner leaderboardSettings];
    self.nameField = [[UITextField alloc] init]; self.nameField.text = s[@"playerName"];
    self.nameField.placeholder = @"Player name (1–24 characters)";
    self.nameField.attributedPlaceholder=[[NSAttributedString alloc] initWithString:self.nameField.placeholder attributes:@{NSForegroundColorAttributeName:Muted()}];
    self.nameField.textColor = UIColor.whiteColor; self.nameField.font=[UIFont systemFontOfSize:15];
    self.nameField.clearButtonMode = UITextFieldViewModeWhileEditing;
    self.nameField.autocapitalizationType = UITextAutocapitalizationTypeNone;
    self.nameField.autocorrectionType = UITextAutocorrectionTypeNo;
    self.nameField.spellCheckingType = UITextSpellCheckingTypeNo;
    self.nameField.returnKeyType = UIReturnKeyDone; self.nameField.delegate = self;
    [self.nameField addTarget:self action:@selector(nameChanged) forControlEvents:UIControlEventEditingChanged];
    self.submitSwitch = [[MegabonkToggle alloc] init]; self.submitSwitch.accessibilityLabel=@"Submit scores automatically";
    self.submitSwitch.on = [s[@"enabled"] boolValue];
    [self.submitSwitch addTarget:self action:@selector(toggleChanged) forControlEvents:UIControlEventValueChanged];
    self.motionSwitch=[[MegabonkToggle alloc] init]; self.motionSwitch.accessibilityLabel=@"Reduce launcher animations";
    self.motionSwitch.on=[NSUserDefaults.standardUserDefaults boolForKey:LauncherMotionKey];
    [self.motionSwitch addTarget:self action:@selector(preferenceChanged:) forControlEvents:UIControlEventValueChanged];
    self.hapticsSwitch=[[MegabonkToggle alloc] init]; self.hapticsSwitch.accessibilityLabel=@"Launcher haptic feedback";
    self.hapticsSwitch.on=LauncherHapticsEnabled();
    [self.hapticsSwitch addTarget:self action:@selector(preferenceChanged:) forControlEvents:UIControlEventValueChanged];
    self.storageSummary=[self.owner modStorageSummary];
}
- (void)viewDidLayoutSubviews { [super viewDidLayoutSubviews]; CGFloat h=CGRectGetHeight(self.view.bounds)>500?56:48; if(self.tableView.rowHeight!=h) self.tableView.rowHeight=h; }
- (void)done { [self.view endEditing:YES]; [self dismissViewControllerAnimated:!LauncherMotionReduced() completion:nil]; }
- (void)preferenceChanged:(MegabonkToggle *)sender {
    if(sender==self.motionSwitch) [NSUserDefaults.standardUserDefaults setBool:sender.on forKey:LauncherMotionKey];
    else if(sender==self.hapticsSwitch) [NSUserDefaults.standardUserDefaults setBool:sender.on forKey:LauncherHapticsKey];
    SelectionFeedback();
}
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
        [self.submitSwitch setOn:NO animated:YES]; [self.owner message:@"Couldn't save leaderboard settings."];
    }
}
- (void)toggleChanged {
    NSString *name = CleanPlayerName(self.nameField.text);
    if (self.submitSwitch.on && !name.length) {
        [self.submitSwitch setOn:NO animated:YES]; [self.owner message:@"Enter a player name before enabling score submissions."]; return;
    }
    if (![self.owner writeLeaderboardName:name enabled:self.submitSwitch.on]) {
        [self.submitSwitch setOn:NO animated:YES]; [self.owner message:@"Couldn't save leaderboard settings."];
    }
}
- (NSInteger)numberOfSectionsInTableView:(UITableView *)table { return 6; }
- (NSInteger)tableView:(UITableView *)table numberOfRowsInSection:(NSInteger)section {
    if(section==0 || section==3) return 2;
    if(section==1) return [self.owner pendingRestore]?3:2;
    return 1;
}
- (UIView *)tableView:(UITableView *)table viewForHeaderInSection:(NSInteger)section {
    UILabel *label=Text(@[@"Leaderboard",@"Game progress",@"Diagnostics",@"Launcher preferences",@"Storage",@"About"][section],12,UIFontWeightSemibold,Muted());
    label.numberOfLines=1; return label;
}
- (NSString *)tableView:(UITableView *)table titleForFooterInSection:(NSInteger)section {
    if (section == 0) return @"Optional community rankings. No manual score submission. Enable only if you want your player name and eligible run results shared.";
    if (section == 1) return @"Backups contain progression and stats only. Restore applies on the next cold launch.";
    if(section==2) return @"Export a sanitized boot log to Files; review it before sharing.";
    if(section==3) return @"Launcher only. In-game settings are unchanged.";
    if(section==5) return @"Unofficial iOS port · Based on OpenBonk";
    return nil;
}
- (CGFloat)tableView:(UITableView *)table heightForFooterInSection:(NSInteger)section {
    NSString *text=[self tableView:table titleForFooterInSection:section]; if(!text.length) return 4;
    CGFloat w=MAX(200,CGRectGetWidth(table.bounds)-12);
    CGRect r=[text boundingRectWithSize:CGSizeMake(w,CGFLOAT_MAX) options:NSStringDrawingUsesLineFragmentOrigin attributes:@{NSFontAttributeName:[UIFont systemFontOfSize:11]} context:nil];
    return ceil(r.size.height)+7;
}
- (UIView *)tableView:(UITableView *)table viewForFooterInSection:(NSInteger)section {
    NSString *text=[self tableView:table titleForFooterInSection:section]; return text.length?Text(text,11,UIFontWeightRegular,Muted()):nil;
}
- (UITableViewCell *)tableView:(UITableView *)table cellForRowAtIndexPath:(NSIndexPath *)path {
    UITableViewCell *cell=[[UITableViewCell alloc] initWithStyle:path.section==4?UITableViewCellStyleValue1:UITableViewCellStyleDefault reuseIdentifier:nil];
    ModernCell(cell,[UIColor colorWithRed:.14 green:.19 blue:.23 alpha:.93]); cell.textLabel.textColor=UIColor.whiteColor; cell.textLabel.font=[UIFont systemFontOfSize:14];
    if(path.section==5) {
        cell.imageView.image=Glyph(@"link",Bone()); cell.textLabel.text=@"GitHub / report an issue"; cell.accessoryType=UITableViewCellAccessoryDisclosureIndicator; return cell;
    }
    if(path.section==4) {
        cell.imageView.image=Glyph(@"internaldrive",Bone()); cell.textLabel.text=@"Installed mods"; cell.detailTextLabel.text=self.storageSummary; cell.detailTextLabel.font=[UIFont systemFontOfSize:13]; cell.detailTextLabel.textColor=Muted(); cell.selectionStyle=UITableViewCellSelectionStyleNone; return cell;
    }
    if(path.section==3) {
        cell.imageView.image=Glyph(path.row==0?@"sparkles":@"waveform.path",Bone());
        cell.textLabel.text=path.row==0?@"Reduce animations":@"Launcher haptic feedback";
        cell.accessoryView=path.row==0?self.motionSwitch:self.hapticsSwitch; cell.selectionStyle=UITableViewCellSelectionStyleNone; return cell;
    }
    if (path.section == 0 && path.row == 0) {
        [self.nameField removeFromSuperview]; self.nameField.translatesAutoresizingMaskIntoConstraints = NO;
        UIImageView *icon=[[UIImageView alloc] initWithImage:Glyph(@"person",Bone())]; icon.translatesAutoresizingMaskIntoConstraints=NO; icon.contentMode=UIViewContentModeScaleAspectFit;
        [cell.contentView addSubview:icon]; [cell.contentView addSubview:self.nameField];
        UILayoutGuide *g=cell.contentView.layoutMarginsGuide;
        [NSLayoutConstraint activateConstraints:@[[icon.leadingAnchor constraintEqualToAnchor:g.leadingAnchor],[icon.centerYAnchor constraintEqualToAnchor:cell.contentView.centerYAnchor],[icon.widthAnchor constraintEqualToConstant:26],[icon.heightAnchor constraintEqualToConstant:26],
            [self.nameField.leadingAnchor constraintEqualToAnchor:icon.trailingAnchor constant:10],[self.nameField.trailingAnchor constraintEqualToAnchor:g.trailingAnchor],
            [self.nameField.topAnchor constraintEqualToAnchor:cell.contentView.topAnchor constant:3],[self.nameField.bottomAnchor constraintEqualToAnchor:cell.contentView.bottomAnchor constant:-3]]];
        cell.selectionStyle=UITableViewCellSelectionStyleNone; return cell;
    }
    if (path.section == 0) {
        cell.imageView.image=Glyph(@"trophy",Accent()); cell.textLabel.text=@"Submit scores automatically"; cell.accessoryView=self.submitSwitch; cell.selectionStyle=UITableViewCellSelectionStyleNone; return cell;
    }
    NSArray *titles=path.section==1?@[@"Export progress backup",@"Restore progress backup",@"Cancel pending restore"]:@[@"Export sanitized boot log"];
    cell.textLabel.text=titles[path.row]; cell.imageView.image=Glyph(path.section==2?@"doc.text":path.row==0?@"arrow.up.doc":path.row==1?@"arrow.down.doc":@"xmark.circle",Bone());
    cell.textLabel.numberOfLines=2; cell.accessoryType=UITableViewCellAccessoryDisclosureIndicator; return cell;
}
- (void)tableView:(UITableView *)table didSelectRowAtIndexPath:(NSIndexPath *)path {
    [table deselectRowAtIndexPath:path animated:!LauncherMotionReduced()]; [self.view endEditing:YES];
    if (path.section == 1 && path.row == 0) [self.owner backupProgress];
    if (path.section == 1 && path.row == 1) [self.owner pickRestore];
    if (path.section == 1 && path.row == 2 && [self.owner pendingRestore]) { [self.owner cancelRestore]; [table reloadData]; }
    if (path.section == 2) [self.owner exportLogs];
    if(path.section==5) {
        UIAlertController *alert=[UIAlertController alertControllerWithTitle:@"Megabonk iOS" message:nil preferredStyle:UIAlertControllerStyleAlert];
        [alert addAction:[UIAlertAction actionWithTitle:@"GitHub repository" style:UIAlertActionStyleDefault handler:^(__unused UIAlertAction *a){
            [UIApplication.sharedApplication openURL:[NSURL URLWithString:@"https://github.com/alfaizusman/megabonk-ios"] options:@{} completionHandler:nil];
        }]];
        [alert addAction:[UIAlertAction actionWithTitle:@"Report an issue" style:UIAlertActionStyleDefault handler:^(__unused UIAlertAction *a){
            [UIApplication.sharedApplication openURL:[NSURL URLWithString:@"https://github.com/alfaizusman/megabonk-ios/issues"] options:@{} completionHandler:nil];
        }]];
        [alert addAction:[UIAlertAction actionWithTitle:@"Cancel" style:UIAlertActionStyleCancel handler:nil]];
        [self presentViewController:alert animated:!LauncherMotionReduced() completion:nil];
    }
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
    NSString *symbol=action==@selector(closeLauncher)?@"sword":action==@selector(openMenu)?@"chest":@"gearshape";
    MegabonkButton *b=ActionButton(title,color,symbol); [b addTarget:self action:action forControlEvents:UIControlEventTouchUpInside];
    [b addTarget:self action:@selector(buttonFeedback) forControlEvents:UIControlEventTouchDown]; return b;
}
- (void)buttonFeedback { SelectionFeedback(); }
- (void)closeLauncher {
    if([self pendingRestore] || [self vanillaPending] || self.gameplayChanged) { [self message:@"Fully close and reopen the app to apply pending changes before playing."]; return; }
    self.played=YES; [self show:NO]; [ArtworkCache() removeAllObjects];
}
- (void)show:(BOOL)visible {
    if(!visible) { [self.overlay removeFromSuperview]; self.overlay=nil; self.statusLabel=nil; self.restoreLabel=nil; self.button=nil; self.playButton=nil; self.vanillaButton=nil; return; }
    UIViewController *root=[self root]; if(self.played || !root || self.overlay.superview) return;
    MegabonkLauncherBackdrop *cover=[[MegabonkLauncherBackdrop alloc] initWithFrame:CGRectZero]; [cover setArtTheme:@"home" animated:NO]; cover.translatesAutoresizingMaskIntoConstraints=NO;
    cover.userInteractionEnabled=YES; cover.overrideUserInterfaceStyle=UIUserInterfaceStyleDark; [root.view addSubview:cover];
    [NSLayoutConstraint activateConstraints:@[[cover.leadingAnchor constraintEqualToAnchor:root.view.leadingAnchor],[cover.trailingAnchor constraintEqualToAnchor:root.view.trailingAnchor],[cover.topAnchor constraintEqualToAnchor:root.view.topAnchor],[cover.bottomAnchor constraintEqualToAnchor:root.view.bottomAnchor]]];
    UILayoutGuide *g=cover.safeAreaLayoutGuide;
    UILabel *eyebrow=Text(@"UNOFFICIAL iOS PORT",12,UIFontWeightBold,UIColor.whiteColor); eyebrow.translatesAutoresizingMaskIntoConstraints=NO; eyebrow.backgroundColor=[Ink() colorWithAlphaComponent:.88]; eyebrow.layer.cornerRadius=5; eyebrow.clipsToBounds=YES; eyebrow.textAlignment=NSTextAlignmentCenter; [cover addSubview:eyebrow];
    [NSLayoutConstraint activateConstraints:@[[eyebrow.topAnchor constraintEqualToAnchor:g.topAnchor constant:16],[eyebrow.widthAnchor constraintGreaterThanOrEqualToConstant:160],[eyebrow.heightAnchor constraintEqualToConstant:25]]];
    UILabel *title=Text(@"MEGABONK",40,UIFontWeightBlack,UIColor.whiteColor); title.translatesAutoresizingMaskIntoConstraints=NO; title.textAlignment=NSTextAlignmentCenter; title.adjustsFontSizeToFitWidth=YES; title.minimumScaleFactor=.5; title.numberOfLines=1; title.hidden=cover.art.image!=nil;
    [cover addSubview:title]; [NSLayoutConstraint activateConstraints:@[[title.centerXAnchor constraintEqualToAnchor:g.centerXAnchor],[title.centerYAnchor constraintEqualToAnchor:g.centerYAnchor constant:-45],[title.widthAnchor constraintLessThanOrEqualToAnchor:g.widthAnchor constant:-40]]];
    UIButton *play=[self launcherButton:@"Play" color:[UIColor colorWithRed:.57 green:.28 blue:.12 alpha:1] action:@selector(closeLauncher)];
    UIButton *mods=[self launcherButton:@"Mods" color:Panel() action:@selector(openMenu)];
    UIButton *settings=[self launcherButton:@"Settings" color:Panel() action:@selector(openSettings)];
    UIStackView *actions=[[UIStackView alloc] initWithArrangedSubviews:@[play,mods,settings]]; actions.axis=UILayoutConstraintAxisHorizontal; actions.distribution=UIStackViewDistributionFillEqually; actions.spacing=8;
    UILabel *status=Text(@"",12,UIFontWeightMedium,UIColor.whiteColor);
    UILabel *restore=Text(@"",12,UIFontWeightMedium,Accent());
    UIButton *vanilla=[UIButton buttonWithType:UIButtonTypeSystem]; [vanilla setTitle:@"Play without mods ›" forState:UIControlStateNormal]; [vanilla setTitleColor:Accent() forState:UIControlStateNormal]; vanilla.titleLabel.font=[UIFont systemFontOfSize:13 weight:UIFontWeightSemibold]; [vanilla addTarget:self action:@selector(requestVanilla) forControlEvents:UIControlEventTouchUpInside]; [vanilla.heightAnchor constraintGreaterThanOrEqualToConstant:44].active=YES; [vanilla setContentCompressionResistancePriority:UILayoutPriorityRequired forAxis:UILayoutConstraintAxisHorizontal];
    UIView *spacer=[[UIView alloc] init];
    [spacer setContentHuggingPriority:UILayoutPriorityDefaultLow forAxis:UILayoutConstraintAxisHorizontal];
    [status setContentHuggingPriority:UILayoutPriorityRequired forAxis:UILayoutConstraintAxisHorizontal];
    UIStackView *info=[[UIStackView alloc] initWithArrangedSubviews:@[status,spacer,vanilla]]; info.alignment=UIStackViewAlignmentCenter; info.spacing=8;
    UIStackView *content=[[UIStackView alloc] initWithArrangedSubviews:@[restore,actions,info]]; content.axis=UILayoutConstraintAxisVertical; content.spacing=4; content.translatesAutoresizingMaskIntoConstraints=NO;
    [cover addSubview:content]; [NSLayoutConstraint activateConstraints:@[[content.bottomAnchor constraintEqualToAnchor:g.bottomAnchor constant:-10],[content.leadingAnchor constraintGreaterThanOrEqualToAnchor:g.leadingAnchor constant:20],[content.trailingAnchor constraintLessThanOrEqualToAnchor:g.trailingAnchor constant:-20],[content.centerXAnchor constraintEqualToAnchor:g.centerXAnchor],[eyebrow.leadingAnchor constraintEqualToAnchor:content.leadingAnchor],[content.widthAnchor constraintLessThanOrEqualToConstant:900],[content.topAnchor constraintGreaterThanOrEqualToAnchor:eyebrow.bottomAnchor constant:8]]];
    NSLayoutConstraint *width=[content.widthAnchor constraintEqualToAnchor:g.widthAnchor constant:-40]; width.priority=UILayoutPriorityDefaultHigh; width.active=YES;
    self.overlay=cover; self.button=mods; self.playButton=play; self.statusLabel=status; self.restoreLabel=restore; self.vanillaButton=vanilla; [self updateStatus];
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
    NativeNavigation(nav); nav.modalTransitionStyle=UIModalTransitionStyleCrossDissolve;
    [host presentViewController:nav animated:!LauncherMotionReduced() completion:nil];
}
- (NSURL *)modsFolder:(NSError **)error {
    NSURL *docs = [self documents];
    if (!docs) return nil;
    NSURL *mods = [docs URLByAppendingPathComponent:@"Mods" isDirectory:YES];
    if (![[NSFileManager defaultManager] createDirectoryAtURL:mods withIntermediateDirectories:YES attributes:nil error:error]) return nil;
    return [mods.URLByResolvingSymlinksInPath.path isEqualToString:mods.path] ? mods : nil;
}
- (NSURL *)pendingURL { return [[self settingsFolder] URLByAppendingPathComponent:@"pending-progress-restore.json"]; }
- (BOOL)pendingRestore {
    NSURL *url = [self pendingURL];
    return url && [[NSFileManager defaultManager] fileExistsAtPath:url.path];
}
- (void)updateStatus {
    NSUInteger skins=[self selectedNames:[self modsFolder:NULL] file:@"active.txt"].count;
    NSUInteger gameplay=[self selectedNames:[self gameplayModsFolder] file:@"enabled.txt"].count;
    BOOL vanilla=[self vanillaActive], pending=[self vanillaPending], restore=[self pendingRestore];
    self.statusLabel.text=vanilla?@"Vanilla session · Choices retained":[NSString stringWithFormat:@"%lu skins · %lu gameplay mods enabled",(unsigned long)skins,(unsigned long)gameplay];
    self.playButton.enabled=!(pending || restore || self.gameplayChanged);
    [self.vanillaButton setTitle:pending?@"Cancel vanilla request":vanilla?@"Play vanilla":@"Play without mods ›" forState:UIControlStateNormal];
    NSURL *url=[[self settingsFolder] URLByAppendingPathComponent:@"restore-status.txt"];
    NSData *data=url?[self boundedData:url max:1024]:nil; NSString *status=data?[[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding]:nil;
    if(restore) self.restoreLabel.text=@"Restore pending · Restart the app";
    else if(pending) self.restoreLabel.text=@"Vanilla mode pending · Restart the app";
    else if(self.gameplayChanged) self.restoreLabel.text=@"Gameplay mod choices changed · Restart the app";
    else if([status isEqualToString:@"restored"]) self.restoreLabel.text=@"Progress restored successfully";
    else if([status isEqualToString:@"rejected"]) self.restoreLabel.text=@"Backup rejected · Existing progress kept";
    else self.restoreLabel.text=@"";
    self.restoreLabel.hidden=self.restoreLabel.text.length==0;
}
- (NSArray<NSString *> *)selectedNames:(NSURL *)folder file:(NSString *)filename {
    NSURL *selection=folder?[folder URLByAppendingPathComponent:filename]:nil;
    if(selection && [filename isEqualToString:@"active.txt"] && ![[NSFileManager defaultManager] fileExistsAtPath:selection.path]) {
        NSMutableArray *initial=[NSMutableArray array];
        NSArray *entries=[[NSFileManager defaultManager] contentsOfDirectoryAtURL:folder includingPropertiesForKeys:@[NSURLIsRegularFileKey,NSURLIsSymbolicLinkKey] options:NSDirectoryEnumerationSkipsHiddenFiles error:NULL];
        for(NSURL *url in entries) { NSNumber *regular=nil,*symlink=nil; [url getResourceValue:&regular forKey:NSURLIsRegularFileKey error:NULL]; [url getResourceValue:&symlink forKey:NSURLIsSymbolicLinkKey error:NULL]; if(SafeLeaf(url.lastPathComponent) && regular.boolValue && !symlink.boolValue) [initial addObject:url.lastPathComponent]; }
        [self writeNames:initial.count==1?initial:@[] folder:folder file:filename];
    }
    NSData *data = selection ? [self boundedData:selection max:4096] : nil;
    NSString *value = data ? [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding] : nil;
    NSMutableArray *names = [NSMutableArray array];
    for (NSString *name in [value componentsSeparatedByCharactersInSet:NSCharacterSet.newlineCharacterSet])
        if (SafeLeaf(name) && ![names containsObject:name]) [names addObject:name];
    return names;
}
- (BOOL)writeNames:(NSArray<NSString *> *)names folder:(NSURL *)folder file:(NSString *)file {
    if (!folder || names.count>4) return NO;
    for(NSString *name in names) if(!SafeLeaf(name)) return NO;
    NSString *value = names.count ? [names componentsJoinedByString:@"\n"] : @"off";
    return [value writeToURL:[folder URLByAppendingPathComponent:file] atomically:YES encoding:NSUTF8StringEncoding error:NULL];
}
- (BOOL)selectName:(NSString *)name folder:(NSURL *)mods {
    if (!mods) return NO;
    NSMutableArray *names = [[self selectedNames:mods file:@"active.txt"] mutableCopy];
    if ([name isEqualToString:@"off"]) [names removeAllObjects];
    else if ([names containsObject:name]) [names removeObject:name];
    else { if (names.count >= 3) return NO; [names addObject:name]; }
    BOOL ok = [self writeNames:names folder:mods file:@"active.txt"];
    if (ok) { skinSelectionGeneration++; [self updateStatus]; }
    return ok;
}
- (NSURL *)gameplayModsFolder {
    NSURL *docs=[self documents]; NSURL *folder=docs?[docs URLByAppendingPathComponent:@"ModPackages" isDirectory:YES]:nil;
    if(!folder || ![[NSFileManager defaultManager] createDirectoryAtURL:folder withIntermediateDirectories:YES attributes:nil error:NULL]) return nil;
    return [folder.URLByResolvingSymlinksInPath.path isEqualToString:folder.path] ? folder : nil;
}
- (NSURL *)packageFolder:(BOOL)gameplay { return gameplay?[self gameplayModsFolder]:[self modsFolder:NULL]; }
- (NSString *)packageList:(BOOL)gameplay { return gameplay?@"enabled.txt":@"active.txt"; }
- (NSURL *)packageURL:(NSString *)name gameplay:(BOOL)gameplay {
    if(!SafeLeaf(name)) return nil; NSURL *folder=[self packageFolder:gameplay]; if(!folder) return nil;
    NSURL *url=[folder URLByAppendingPathComponent:name]; NSNumber *regular=nil,*symlink=nil;
    if(![url getResourceValue:&regular forKey:NSURLIsRegularFileKey error:NULL] ||
       ![url getResourceValue:&symlink forKey:NSURLIsSymbolicLinkKey error:NULL] ||
       !regular.boolValue || symlink.boolValue || ![url.URLByResolvingSymlinksInPath.path isEqualToString:url.path]) return nil;
    return url;
}
- (NSString *)packageMetadataKey:(NSString *)name gameplay:(BOOL)gameplay {
    return [NSString stringWithFormat:@"%@/%@",gameplay?@"gameplay":@"skin",name];
}
- (NSURL *)packageMetadataURL {
    return [[self settingsFolder] URLByAppendingPathComponent:@"launcher-mod-labels.json"];
}
- (NSMutableDictionary *)packageMetadata {
    NSData *data=[self boundedData:[self packageMetadataURL] max:1024*1024];
    id object=data?[NSJSONSerialization JSONObjectWithData:data options:0 error:NULL]:nil;
    return [object isKindOfClass:NSDictionary.class]?[object mutableCopy]:[NSMutableDictionary dictionary];
}
- (BOOL)writePackageMetadata:(NSDictionary *)meta {
    NSURL *url=[self packageMetadataURL];
    if(!url || ![NSJSONSerialization isValidJSONObject:meta]) return NO;
    NSData *data=[NSJSONSerialization dataWithJSONObject:meta options:0 error:NULL];
    return data.length>0 && data.length<=1024*1024 && [data writeToURL:url options:NSDataWritingAtomic error:NULL];
}
- (NSString *)originalPackageName:(NSString *)name {
    if(name.length>9 && [name characterAtIndex:8]=='-') {
        NSString *prefix=[name substringToIndex:8];
        NSCharacterSet *hex=[NSCharacterSet characterSetWithCharactersInString:@"0123456789abcdefABCDEF"];
        if([prefix rangeOfCharacterFromSet:hex.invertedSet].location==NSNotFound) return [name substringFromIndex:9];
    }
    return name;
}
- (BOOL)savePackageDetails:(NSString *)name gameplay:(BOOL)gameplay title:(NSString *)title note:(NSString *)note {
    if(![self packageURL:name gameplay:gameplay] || title.length>72 || note.length>240) return NO;
    NSString *key=[self packageMetadataKey:name gameplay:gameplay];
    NSMutableDictionary *meta=[self packageMetadata]; id existing=meta[key];
    NSMutableDictionary *entry=[existing isKindOfClass:NSDictionary.class]?[existing mutableCopy]:[NSMutableDictionary dictionary];
    entry[@"title"]=CleanLabel(title,72); entry[@"note"]=CleanLabel(note,240);
    meta[key]=entry; return [self writePackageMetadata:meta];
}
- (void)recordPackageImport:(NSString *)name gameplay:(BOOL)gameplay {
    NSMutableDictionary *meta=[self packageMetadata]; NSString *key=[self packageMetadataKey:name gameplay:gameplay];
    meta[key]=@{@"imported":@([NSDate date].timeIntervalSince1970)}; [self writePackageMetadata:meta];
}
- (void)removePackageDetails:(NSString *)name gameplay:(BOOL)gameplay {
    NSMutableDictionary *meta=[self packageMetadata]; [meta removeObjectForKey:[self packageMetadataKey:name gameplay:gameplay]];
    [self writePackageMetadata:meta];
}
- (NSArray<NSDictionary *> *)packages:(BOOL)gameplay {
    NSURL *folder=[self packageFolder:gameplay]; NSArray *enabled=[self selectedNames:folder file:[self packageList:gameplay]];
    NSArray *keys=@[NSURLFileSizeKey,NSURLCreationDateKey,NSURLContentModificationDateKey];
    NSArray<NSURL *> *entries=folder?[[NSFileManager defaultManager] contentsOfDirectoryAtURL:folder includingPropertiesForKeys:keys options:NSDirectoryEnumerationSkipsHiddenFiles error:NULL]:nil;
    NSDictionary *meta=[self packageMetadata]; NSMutableArray<NSDictionary *> *results=[NSMutableArray array];
    for(NSURL *entry in entries) {
        NSString *name=entry.lastPathComponent; NSURL *url=[self packageURL:name gameplay:gameplay]; if(!url) continue;
        NSNumber *size=nil; if(![url getResourceValue:&size forKey:NSURLFileSizeKey error:NULL] || !size) continue;
        NSString *original=[self originalPackageName:name]; NSString *fallback=original.stringByDeletingPathExtension;
        // Keep the stored filename exact; clean only the display title.
        if(fallback.length>3 && [fallback.lowercaseString hasSuffix:@"-ios"]) fallback=[fallback substringToIndex:fallback.length-4];
        if(fallback.length>3 && [fallback characterAtIndex:2]=='-' &&
           [[fallback substringToIndex:2] rangeOfCharacterFromSet:NSCharacterSet.decimalDigitCharacterSet.invertedSet].location==NSNotFound) fallback=[fallback substringFromIndex:3];
        NSString *clean=[fallback stringByReplacingOccurrencesOfString:@"_" withString:@" "];
        id raw=meta[[self packageMetadataKey:name gameplay:gameplay]];
        NSDictionary *details=[raw isKindOfClass:NSDictionary.class]?raw:@{};
        NSString *title=CleanLabel(details[@"title"],72), *note=CleanLabel(details[@"note"],240);
        NSDate *date=nil; id imported=details[@"imported"]; BOOL known=[imported isKindOfClass:NSNumber.class] && [imported doubleValue]>0 && [imported doubleValue]<4102444800.0;
        if(known) date=[NSDate dateWithTimeIntervalSince1970:[imported doubleValue]];
        else if(![entry getResourceValue:&date forKey:NSURLCreationDateKey error:NULL] || !date)
            [entry getResourceValue:&date forKey:NSURLContentModificationDateKey error:NULL];
        [results addObject:@{@"name":name,@"title":title.length?title:clean,@"customTitle":title,@"note":note,@"original":original,
          @"enabled":@([enabled containsObject:name]),@"bytes":size,@"size":[NSByteCountFormatter stringFromByteCount:size.longLongValue countStyle:NSByteCountFormatterCountStyleFile],
          @"date":date?:[NSDate dateWithTimeIntervalSince1970:0],@"dateKnown":@(known)}];
    }
    return results;
}
- (NSString *)modStorageSummary {
    unsigned long long bytes=0; NSUInteger count=0;
    for(NSNumber *mode in @[@NO,@YES]) {
        BOOL gameplay=mode.boolValue; NSURL *folder=[self packageFolder:gameplay];
        NSArray<NSURL *> *entries=folder?[[NSFileManager defaultManager] contentsOfDirectoryAtURL:folder includingPropertiesForKeys:@[NSURLFileSizeKey] options:NSDirectoryEnumerationSkipsHiddenFiles error:NULL]:nil;
        for(NSURL *entry in entries) {
            NSURL *url=[self packageURL:entry.lastPathComponent gameplay:gameplay]; if(!url) continue;
            NSNumber *size=nil; if(![url getResourceValue:&size forKey:NSURLFileSizeKey error:NULL] || !size) continue;
            count++; unsigned long long n=size.unsignedLongLongValue;
            if(ULLONG_MAX-bytes>=n) bytes+=n;
        }
    }
    return [NSString stringWithFormat:@"%lu ZIPs · %@",(unsigned long)count,[NSByteCountFormatter stringFromByteCount:(long long)MIN(bytes,(unsigned long long)LLONG_MAX) countStyle:NSByteCountFormatterCountStyleFile]];
}
- (BOOL)setPackage:(NSString *)name gameplay:(BOOL)gameplay enabled:(BOOL)enabled {
    if(![self packageURL:name gameplay:gameplay]) return NO;
    NSURL *folder=[self packageFolder:gameplay]; NSString *filename=[self packageList:gameplay];
    NSMutableArray *current=[[self selectedNames:folder file:filename] mutableCopy]; BOOL was=[current containsObject:name];
    if(was==enabled) return YES;
    if(enabled) { if(current.count>=(gameplay?4:3)) return NO; [current addObject:name]; }
    else [current removeObject:name];
    if(![self writeNames:current folder:folder file:filename]) return NO;
    if(gameplay) self.gameplayChanged=YES; else skinSelectionGeneration++;
    [self updateStatus]; return YES;
}
- (BOOL)disablePackages:(BOOL)gameplay {
    NSURL *folder=[self packageFolder:gameplay]; NSString *filename=[self packageList:gameplay];
    BOOL had=[self selectedNames:folder file:filename].count>0;
    if(![self writeNames:@[] folder:folder file:filename]) return NO;
    if(gameplay && had) self.gameplayChanged=YES; else if(!gameplay) skinSelectionGeneration++;
    [self updateStatus]; return YES;
}
- (BOOL)deletePackage:(NSString *)name gameplay:(BOOL)gameplay {
    NSURL *url=[self packageURL:name gameplay:gameplay]; if(!url) return NO;
    // Persist the disabled state before removing the exact regular imported ZIP.
    if(![self setPackage:name gameplay:gameplay enabled:NO]) return NO;
    BOOL removed=[[NSFileManager defaultManager] removeItemAtURL:url error:NULL];
    if(removed) [self removePackageDetails:name gameplay:gameplay];
    [self updateStatus]; return removed;
}
- (void)pickMod:(BOOL)gameplay {
    UIViewController *host=[self top]; if(!host || self.pickerPurpose!=PickerNone || host.isBeingDismissed) return;
    UIDocumentPickerViewController *picker=[[UIDocumentPickerViewController alloc] initWithDocumentTypes:@[@"public.zip-archive"] inMode:UIDocumentPickerModeImport];
    self.pickerPurpose=gameplay?PickerGameplay:PickerSkin; picker.delegate=self; picker.allowsMultipleSelection=NO;
    [host presentViewController:picker animated:YES completion:nil];
}
- (void)openMods:(BOOL)gameplay {
    UIViewController *host=[self top]; if(!host || host.presentedViewController || self.played) return;
    MegabonkModsController *mods=[[MegabonkModsController alloc] initWithOwner:self gameplay:gameplay]; self.manager=mods;
    UINavigationController *nav=[[UINavigationController alloc] initWithRootViewController:mods]; NativeNavigation(nav);
    nav.modalTransitionStyle=UIModalTransitionStyleCrossDissolve; [host presentViewController:nav animated:!LauncherMotionReduced() completion:nil];
}
- (void)openGameplayMods { [self openMods:YES]; }
- (void)openMenu { [self openMods:NO]; }
- (NSURL *)vanillaRequest { return [[self settingsFolder] URLByAppendingPathComponent:@"vanilla-next.txt"]; }
- (BOOL)vanillaPending { NSURL *u=[self vanillaRequest]; return u && [[NSFileManager defaultManager] fileExistsAtPath:u.path]; }
- (BOOL)vanillaActive { NSData *d=[self boundedData:[[self settingsFolder] URLByAppendingPathComponent:@"vanilla-active.txt"] max:16]; NSString *s=d?[[NSString alloc] initWithData:d encoding:NSUTF8StringEncoding]:nil; return [s isEqualToString:@"1"]; }
- (void)requestVanilla {
    if([self vanillaActive]) { [self closeLauncher]; return; }
    if([self vanillaPending]) {
        UIAlertController *a=[UIAlertController alertControllerWithTitle:@"Cancel vanilla mode?" message:@"Your installed mods and enabled choices are unchanged." preferredStyle:UIAlertControllerStyleAlert];
        [a addAction:[UIAlertAction actionWithTitle:@"Keep" style:UIAlertActionStyleCancel handler:nil]];
        [a addAction:[UIAlertAction actionWithTitle:@"Cancel request" style:UIAlertActionStyleDefault handler:^(__unused UIAlertAction *action) { if(![[NSFileManager defaultManager] removeItemAtURL:[self vanillaRequest] error:NULL]) [self message:@"Could not cancel vanilla request."]; [self updateStatus]; }]];
        [[self top] presentViewController:a animated:YES completion:nil]; return;
    }
    NSURL *url=[self vanillaRequest]; if(!url || ![@"1" writeToURL:url atomically:YES encoding:NSUTF8StringEncoding error:NULL]) { [self message:@"Could not request vanilla mode."]; return; }
    [self updateStatus]; [self message:@"Close and reopen the app to play one session without mods. Your enabled choices are retained, and return on the following cold launch."];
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
- (void)exportPackage:(NSString *)name gameplay:(BOOL)gameplay {
    UIViewController *host=[self top]; NSURL *source=[self packageURL:name gameplay:gameplay];
    if(!host || host.isBeingDismissed || !source || self.pickerPurpose!=PickerNone) { [self message:@"Installed ZIP is unavailable."]; return; }
    NSURL *folder=[[NSURL fileURLWithPath:NSTemporaryDirectory() isDirectory:YES]
        URLByAppendingPathComponent:[@"megabonk-export-" stringByAppendingString:NSUUID.UUID.UUIDString] isDirectory:YES];
    NSString *original=[self originalPackageName:name]; if(!SafeLeaf(original)) original=name;
    NSURL *destination=[folder URLByAppendingPathComponent:original];
    if(![[NSFileManager defaultManager] createDirectoryAtURL:folder withIntermediateDirectories:YES attributes:nil error:NULL] ||
       ![[NSFileManager defaultManager] copyItemAtURL:source toURL:destination error:NULL]) {
        [[NSFileManager defaultManager] removeItemAtURL:folder error:NULL]; [self message:@"Couldn't copy installed ZIP for export."]; return;
    }
    self.exportFolder=folder; self.pickerPurpose=PickerExport;
    UIDocumentPickerViewController *picker=[[UIDocumentPickerViewController alloc] initForExportingURLs:@[destination] asCopy:YES];
    picker.delegate=self; [host presentViewController:picker animated:!LauncherMotionReduced() completion:nil];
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
    if (purpose != PickerSkin && purpose != PickerGameplay) return;
    if (!url || ![url.pathExtension.lowercaseString isEqualToString:@"zip"]) {
        [self message:@"Choose a mod ZIP."]; return;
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
    NSURL *mods = purpose == PickerGameplay ? [self gameplayModsFolder] : [self modsFolder:&error];
    NSString *original = [url.lastPathComponent stringByReplacingOccurrencesOfString:@":" withString:@"_"];
    original = [original stringByReplacingOccurrencesOfString:@"\\" withString:@"_"];
    original = [[original componentsSeparatedByCharactersInSet:NSCharacterSet.newlineCharacterSet] componentsJoinedByString:@"_"];
    if (original.length > 100) original = [@"skin-" stringByAppendingString:[original substringFromIndex:original.length-80]];
    NSString *name = [NSString stringWithFormat:@"%@-%@", [NSUUID.UUID.UUIDString substringToIndex:8], original];
    NSURL *dest = [mods URLByAppendingPathComponent:name];
    BOOL copied = mods && [[NSFileManager defaultManager] copyItemAtURL:url toURL:dest error:&error];
    if (scoped) [url stopAccessingSecurityScopedResource];
    if(copied) [self recordPackageImport:name gameplay:purpose==PickerGameplay];
    if (purpose == PickerGameplay) {
        if(copied) { [self.manager reloadPackages]; [self.manager showToast:@"Import complete · Ready to enable"]; SelectionFeedback(); }
        else [self message:@"Could not import package."];
        return;
    }
    BOOL selected = copied && [self selectName:name folder:mods];
    if(copied) { [self.manager reloadPackages]; [self.manager showToast:selected?@"Import complete · Skin enabled":@"Import complete · Ready to enable"]; SelectionFeedback(); }
    else [self message:@"Couldn't import ZIP."];

}
@end

extern "C" void MegabonkShowSkinPicker(int visible) {
    dispatch_async(dispatch_get_main_queue(), ^{ [[MegabonkSkinPicker shared] show:visible != 0]; });
}
extern "C" int MegabonkSkinSelectionGeneration(void) { return skinSelectionGeneration; }
