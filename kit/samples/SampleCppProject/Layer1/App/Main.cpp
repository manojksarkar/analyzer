#include "Math/Utils.h"
#include "Flow/Flowcharts.h"
#include "Poly/Dispatch.h"
#include "Types/Types.h"
#include "Types/PointRect.h"
#include "Direction/ReadWrite.h"
#include "Hub/Hub.h"
#include "Outer/Inner/Helper.h"
#include "Sample/Core/Core.h"
#include "Sample/Lib/Lib.h"
#include "Sample/Util/Util.h"
#include "Access/AccessVisibility.h"
#include "Access/AccessMatrix.h"
#include "Poly/Callbacks.h"
#include "Flow/BuildMacros.h"
#include "Direction/MemberWrites.h"
#include "Direction/ParamWrites.h"
#include "Direction/TypedefPointers.h"
#include "Direction/VoidReturn.h"
#include "Direction/CallWrites.h"
#include "Direction/PointerSteps.h"
#include "Direction/MacroWrites.h"

PUBLIC int g_globalResult = 0;

PUBLIC int calculate() {
    int sum = add(10, 5);
    int both = computeBoth(3, 4);  // math: external->computeBoth->add,subtract (internal)
    int product = multiply(sum + both, 3);
    int raised = power(2, 5);  // math: external->power->multiply (internal)
    return product + raised;
}

PUBLIC int calculateWithCallback() {
    int viaAdd = applyWithCallback(&add, 2, 3);
    int viaSubtract = applyWithCallback(&subtract, 10, 4);
    return viaAdd + viaSubtract;
}

PUBLIC int calculateWithPolymorphism() {
    AddOperation addOp;
    MultiplyOperation mulOp;
    Operation* base = &addOp;
    int v1 = applyWithOperation(base, 1, 2);
    base = &mulOp;
    int v2 = applyWithOperation(base, 3, 4);
    return v1 + v2;
}

PRIVATE int runEnumTests() {
    Status s = getDefaultStatus();
    Color c = nextColor(getDefaultColor());
    Mode_t m = setMode(MODE_ACTIVE);
    int h = enumWithHelper(7);  // tests/enum -> outer
    (void)m;
    return static_cast<int>(s) + static_cast<int>(c) + h;
}

PRIVATE int runTypeTests() {
    Point p = {1, 2};
    int sum = pointSum(p);
    int cross = pointSumWithAdd(3, 4);  // tests/structs -> math
    getPointX(p);
    scalePoint(p, 2);
    Rect r = {{0, 0}, {10, 10}};
    int area = rectArea(&r);
    Data d;
    d.i = 42;
    int vi = getDataAsInt(d);
    noop();
    return sum + area + vi + cross;
}

PRIVATE int runNestedFolderTests() {
    int a = nestedHelper(21);
    int b = helperCompute(10);  // outer calls math
    int h = hubCompute(a, b);   // hub calls multiple units
    return a + b + h;
}

PRIVATE int runDirectionTests() {
    int v = readGlobal();
    writeGlobal(10);
    int rw = readWriteGlobal(5);
    indirectWrite(20);
    int da = directionAdd(1, 2);  // tests/direction -> math
    return v + rw + da;
}

PRIVATE int runSampleTests() {
    // Core calls — App is external caller for Sample/Core behaviour diagrams
    int a = coreAdd(3, 4);
    int b = coreProcess(10, 100);
    int c = coreOrchestrate(a, b);
    int d = corePipeline(a);
    int e = coreNestedBranch(a, b);
    int f = coreWhileCount(10);
    int g = coreEarlyReturn(50);
    int h = coreDoWhileClamp(500, 200);
    int ii = coreMultiCallChain(a, b, 3);

    // Lib calls — App is external caller for Sample/Lib behaviour diagrams
    int la = libAdd(1, 2);
    int lm = libMultiply(3, 4);
    int labs = libAbs(-7);
    int lmax = libMax(la, lm);
    int lls = libLinearScale(50, 100, 200);

    // Util calls — App is external caller for Sample/Util behaviour diagrams
    int ua = utilAbs(-5);
    int uc = utilChain(ua);
    int ub = utilBlend(10, 90, 30);
    int ul = utilLoopAccum(5);

    coreSetResult(a + b + c + d + e + f + g + h + ii + la + lm + labs + lmax + lls + ua + uc + ub + ul);
    return coreGetCount();
}

PRIVATE int runAccessTests() {
    DbSession s;
    int o = s.open(3);
    int st = s.status();
    int b = accessSessionBudget();
    return o + st + b;
}

PRIVATE int runMatrixTests() {
    // Every call here is a CROSS-FILE caller, which is what separates the published
    // cells of the matrix from the buried ones. The members deliberately left out --
    // mtxUnmarkedUncalled, mtxPublicUncalled, MtxStruct::exposedUncalled -- are the
    // cells that must stay buried for want of one.
    MtxStruct s;
    MtxConflict c;
    int a = mtxUnmarkedCalled(1);
    int b = s.plain(2) + s.exposed(3);
    int d = mtxCallSealed(s);
    int e = mtxCallMarkedPublic(c);
    int f = mtxUseDerived(4);
    int g = c.markedPrivateUnderPublic(5);
    return a + b + d + e + f + g;
}

// App is the other component calling into Cross: cbDispatch's dynamic behaviour entry exists
// only because its call through `s_ops->onRead` is linked (review SWE3-026, -027).
PRIVATE int runCallbackTests() {
    int r = cbUserRun(2);
    return r + cbDispatch(3);
}

// Calls every public MwTable method from another unit, so each has an interface row
// and its Direction can be read (SWE3-025).
PUBLIC int runMemberWriteTests() {
    MwTable table;
    MwTable copy;
    table.mwDeleteEntry(1);
    table.mwClearAll();
    table.mwResetAll();
    table.mwBumpBase();
    table.mwInsertX(2);
    table.mwMarkRow(3);
    table.mwDump();
    table.mwCopyTo(copy);
    table.mwResetHelper();
    table.mwMarkFound(0);
    return 0;
}

// Calls every ParamWrites function from another unit, so each has an interface row
// and its Direction can be read (a write through a parameter, SWE3-UI-05).
PUBLIC int runParamWriteTests() {
    PwNode node = {3, 0};
    int buf[4] = {0, 0, 0, 0};
    PwList list;
    list.pwDeleteNode(&node);
    pwClearNode(&node);
    pwResetNode(node);
    pwFillBuffer(buf, 4);
    pwStepFill(buf, 4);
    pwClearViaCopy(&node);
    pwMarkViaRef(&node);
    pwWalk(&node);
    pwByValue(node);
    pwClearNext(&node);
    pwPassOn(&node);
    pwLambda();
    return node.length + buf[0];
}

// Calls every TypedefPointers function from another unit, so each has a test specification
// (SWE.4 S4-5: a pointer by typedef). Here each is a mock: `&entry` is what it sets.
PUBLIC int runTypedefPointerTests() {
    TpEntry_t entry = {0, 0};
    tpSetLba(&entry, 7);
    tpClear(&entry);
    return tpGetLba(&entry) + tpLoad(3);
}

// Calls every VoidReturn function from another unit, so each has an interface row and its
// Direction can be read (S3-23: a `VOID` return is no value).
PUBLIC int runVoidReturnTests() {
    vrStore(4);
    vrClear();
    vrPeek();
    return vrBuffer() != 0 ? 1 : 0;
}

// Calls every CallWrites function from another unit, so each has an interface row and its
// Direction can be read (S3-22: a call that writes is a write).
PUBLIC int runCallWriteTests() {
    CwList list;
    CwOwner owner;
    cwMemset();
    cwMemcpy();
    cwFillGlobal();
    cwPeekGlobal();
    cwLookGlobal();
    cwRefGlobal();
    cwLibGlobal();
    cwLibReadGlobal();
    cwFillTable();
    cwPassOnGlobal();
    cwClearGlobalList();
    cwCountGlobalList();
    cwTouchGlobalList();
    cwLibResetGlobalList();
    cwClearVia(&list);
    owner.cwReset();
    owner.cwLook();
    owner.cwFillMember();
    return list.cwCount();
}

// Calls every PointerSteps method from another unit, so each has an interface row and its
// Direction can be read (S3-31: a pointer moved along an array).
PUBLIC int runPointerStepTests() {
    PsSteps steps;
    steps.psPutPlus(1);
    steps.psPutAddrPlus(2);
    steps.psPutNext(3);
    steps.psPutFromEnd(4);
    steps.psPutRow(1);
    steps.psClearFrom(5);
    steps.psMeasure(6);
    return steps.psPeekPlus(1);
}

// Calls every MacroWrites function from another unit, so each has an interface row and its
// Direction can be read (S3-21: a write inside a macro, a whole-object `=`).
PUBLIC int runMacroWriteTests() {
    MxRec rec = {1, 2};
    MxRec out;
    MxOwner owner;
    int n = 0;
    mxRaiseFlag();
    mxBump();
    mxClear();
    mxLook();
    mxFillThrough(&n);
    mxTakeRec(rec);
    mxGiveRec(&out);
    mxCopyLocal();
    owner.mxTake(rec);
    owner.mxMark();
    return n + out.a;
}

PUBLIC int main() {
    int result1 = calculate();
    int result2 = calculateWithCallback();
    int result3 = calculateWithPolymorphism();
    int result4 = runEnumTests();
    int result5 = runTypeTests();
    int result6 = runNestedFolderTests();
    int result7 = runDirectionTests();
    int result8 = runFlowTests();
    int result9 = runSampleTests();
    int result10 = fnVeryLongLinearPipeline(7);
    int result11 = runAccessTests();
    int result12 = runMatrixTests();
    int result13 = runCallbackTests();
    int result14 = flowBuildConfig(5);
    int result15 = runMemberWriteTests();
    int result16 = runParamWriteTests();
    int result17 = runTypedefPointerTests();
    int result18 = runVoidReturnTests();
    int result19 = runCallWriteTests();
    int result20 = runPointerStepTests();
    int result21 = runMacroWriteTests();
    g_globalResult = result1 + result2 + result3 + result4 + result5 + result6 + result7 + result8 + result9 + result10 + result11 + result12 + result13 + result14 + result15 + result16 + result17 + result18 + result19 + result20 + result21;
    return g_globalResult;
}
