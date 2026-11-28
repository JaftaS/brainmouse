"""Generate a self-contained Xcode project without third-party generators."""
from pathlib import Path
import hashlib

ROOT=Path(__file__).resolve().parent
def ident(name):return hashlib.sha1(name.encode()).hexdigest()[:24].upper()
objects=[]
def obj(name,body):objects.append(f'\t\t{ident(name)} = {{ {body} }};')
def refs(names):return '('+','.join(ident(name) for name in names)+',)'
app_files=sorted(p.name for p in (ROOT/'BrainMouse').glob('*.swift'))
test_files=sorted(p.name for p in (ROOT/'BrainMouseTests').glob('*.swift'))
for folder,files in [('BrainMouse',app_files),('BrainMouseTests',test_files)]:
    for file in files:
        name=folder+'/'+file
        obj(name, f'isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = "{file}"; sourceTree = "<group>";')
        obj(name+'-build',f'isa = PBXBuildFile; fileRef = {ident(name)};')
    obj(folder+'-group',f'isa = PBXGroup; path = {folder}; sourceTree = "<group>"; children = {refs([folder+"/"+f for f in files])};')
obj('app-product','isa = PBXFileReference; explicitFileType = wrapper.application; path = BrainMouse.app; sourceTree = BUILT_PRODUCTS_DIR;')
obj('test-product','isa = PBXFileReference; explicitFileType = wrapper.cfbundle; path = BrainMouseTests.xctest; sourceTree = BUILT_PRODUCTS_DIR;')
obj('products',f'isa = PBXGroup; name = Products; sourceTree = "<group>"; children = {refs(["app-product","test-product"])};')
obj('root-group',f'isa = PBXGroup; sourceTree = "<group>"; children = {refs(["BrainMouse-group","BrainMouseTests-group","products"])};')
for target,folder,files in [('app','BrainMouse',app_files),('test','BrainMouseTests',test_files)]:
    obj(target+'-sources',f'isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = {refs([folder+"/"+f+"-build" for f in files])}; runOnlyForDeploymentPostprocessing = 0;')
    for phase,kind in [('frameworks','PBXFrameworksBuildPhase'),('resources','PBXResourcesBuildPhase')]:
        obj(target+'-'+phase,f'isa = {kind}; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0;')
obj('test-proxy',f'isa = PBXContainerItemProxy; containerPortal = {ident("project")}; proxyType = 1; remoteGlobalIDString = {ident("app-target")}; remoteInfo = BrainMouse;')
obj('test-dependency',f'isa = PBXTargetDependency; target = {ident("app-target")}; targetProxy = {ident("test-proxy")};')
for name in ['project','app','test']:
    for configuration in ['Debug','Release']:
        common='CLANG_ENABLE_MODULES = YES; SWIFT_VERSION = 5.0; IPHONEOS_DEPLOYMENT_TARGET = 16.0; SDKROOT = iphoneos; '
        if name=='project':settings=common+('SWIFT_OPTIMIZATION_LEVEL = "-Onone"; ENABLE_TESTABILITY = YES; DEBUG_INFORMATION_FORMAT = dwarf; ' if configuration=='Debug' else 'SWIFT_OPTIMIZATION_LEVEL = "-O"; DEBUG_INFORMATION_FORMAT = "dwarf-with-dsym"; ')
        else:
            settings=common+'CODE_SIGN_STYLE = Automatic; PRODUCT_NAME = "$(TARGET_NAME)"; TARGETED_DEVICE_FAMILY = 1; SUPPORTED_PLATFORMS = "iphoneos iphonesimulator"; SWIFT_STRICT_CONCURRENCY = minimal; '
            if name=='app':settings+='PRODUCT_BUNDLE_IDENTIFIER = dev.brainmouse.ios; INFOPLIST_FILE = BrainMouse/Info.plist; GENERATE_INFOPLIST_FILE = NO; '
            else:settings+='PRODUCT_BUNDLE_IDENTIFIER = dev.brainmouse.ios.tests; GENERATE_INFOPLIST_FILE = YES; TEST_HOST = "$(BUILT_PRODUCTS_DIR)/BrainMouse.app/BrainMouse"; BUNDLE_LOADER = "$(TEST_HOST)"; '
        obj(name+'-'+configuration,f'isa = XCBuildConfiguration; name = {configuration}; buildSettings = {{ {settings} }};')
    obj(name+'-configs',f'isa = XCConfigurationList; buildConfigurations = {refs([name+"-Debug",name+"-Release"])}; defaultConfigurationIsVisible = 0; defaultConfigurationName = Release;')
for target,name,product,ptype in [('app','BrainMouse','app-product','com.apple.product-type.application'),('test','BrainMouseTests','test-product','com.apple.product-type.bundle.unit-test')]:
    deps=refs(['test-dependency']) if target=='test' else '()'
    obj(target+'-target',f'isa = PBXNativeTarget; name = {name}; productName = {name}; productType = "{ptype}"; productReference = {ident(product)}; buildConfigurationList = {ident(target+"-configs")}; buildPhases = {refs([target+"-sources",target+"-frameworks",target+"-resources"])}; buildRules = (); dependencies = {deps};')
obj('project',f'isa = PBXProject; attributes = {{ LastUpgradeCheck = 1600; BuildIndependentTargetsInParallel = YES; }}; buildConfigurationList = {ident("project-configs")}; compatibilityVersion = "Xcode 14.0"; developmentRegion = en; hasScannedForEncodings = 0; knownRegions = (en,Base,); mainGroup = {ident("root-group")}; productRefGroup = {ident("products")}; projectDirPath = ""; projectRoot = ""; targets = {refs(["app-target","test-target"])};')
project=ROOT/'BrainMouse.xcodeproj';project.mkdir(exist_ok=True)
(project/'project.pbxproj').write_text('// !$*UTF8*$!\n{ archiveVersion = 1; classes = {}; objectVersion = 56; objects = {\n'+'\n'.join(objects)+f'\n}}; rootObject = {ident("project")};\n}}\n',encoding='utf-8')
scheme_dir=project/'xcshareddata'/'xcschemes';scheme_dir.mkdir(parents=True,exist_ok=True)
def buildable(target,name):return f'<BuildableReference BuildableIdentifier="primary" BlueprintIdentifier="{ident(target+"-target")}" BuildableName="{name}" BlueprintName="{name.split(".")[0]}" ReferencedContainer="container:BrainMouse.xcodeproj"/>'
scheme=f'''<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion="1600" version="1.3">
<BuildAction parallelizeBuildables="YES" buildImplicitDependencies="YES"><BuildActionEntries><BuildActionEntry buildForTesting="YES" buildForRunning="YES" buildForProfiling="YES" buildForArchiving="YES" buildForAnalyzing="YES">{buildable('app','BrainMouse.app')}</BuildActionEntry></BuildActionEntries></BuildAction>
<TestAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" shouldUseLaunchSchemeArgsEnv="YES"><Testables><TestableReference skipped="NO">{buildable('test','BrainMouseTests.xctest')}</TestableReference></Testables></TestAction>
<LaunchAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" launchStyle="0" useCustomWorkingDirectory="NO" ignoresPersistentStateOnLaunch="NO" debugDocumentVersioning="YES" debugServiceExtension="internal" allowLocationSimulation="YES"><BuildableProductRunnable runnableDebuggingMode="0">{buildable('app','BrainMouse.app')}</BuildableProductRunnable></LaunchAction>
<ProfileAction buildConfiguration="Release" shouldUseLaunchSchemeArgsEnv="YES" savedToolIdentifier="" useCustomWorkingDirectory="NO" debugDocumentVersioning="YES"><BuildableProductRunnable runnableDebuggingMode="0">{buildable('app','BrainMouse.app')}</BuildableProductRunnable></ProfileAction>
<AnalyzeAction buildConfiguration="Debug"/><ArchiveAction buildConfiguration="Release" revealArchiveInOrganizer="YES"/></Scheme>
'''
(scheme_dir/'BrainMouse.xcscheme').write_text(scheme,encoding='utf-8')
print('Generated BrainMouse.xcodeproj with app, test target, and shared scheme.')
