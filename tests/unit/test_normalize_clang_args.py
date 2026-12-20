"""core.config.normalize_clang_args: -D_WIN32 for an Arm bare-metal target (review SWE3-012).

An Arm bare-metal target leaves _WIN32 undefined, so a branch under `#if (TARGET_EMULATOR)` (a
guard built on _WIN32) is cut before libclang sees it and its boxes are missing from the chart.
"""
import os
import sys

import pytest

pytestmark = pytest.mark.unit

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "engine"))

from core.config import normalize_clang_args


def test_arm_target_gets_win32():
    assert normalize_clang_args(["--target=arm-none-eabi"]) == [
        "--target=arm-none-eabi", "-D_WIN32"]


def test_arm_target_keeps_other_args():
    args = ["--target=arm-none-eabi", "-I/inc", "-DFOO=1"]
    assert normalize_clang_args(args) == args + ["-D_WIN32"]


def test_win32_already_set_is_left_alone():
    args = ["--target=arm-none-eabi", "-D_WIN32"]
    assert normalize_clang_args(args) == args


def test_win32_undefined_is_left_alone():
    args = ["--target=arm-none-eabi", "-U_WIN32"]
    assert normalize_clang_args(args) == args


def test_armclang_spelling_gets_win32_too():
    # armclang writes `arm-arm-none-eabi` - the form compile_commands carry
    assert normalize_clang_args(["--target=arm-arm-none-eabi"]) == [
        "--target=arm-arm-none-eabi", "-D_WIN32"]


def test_two_token_target_form_gets_win32():
    assert normalize_clang_args(["--target", "arm-none-eabi"]) == [
        "--target", "arm-none-eabi", "-D_WIN32"]


def test_other_target_is_left_alone():
    args = ["--target=x86_64-pc-linux"]
    assert normalize_clang_args(args) == args


def test_empty_is_left_alone():
    assert normalize_clang_args([]) == []
    assert normalize_clang_args(None) == []


def test_single_dash_target_form_gets_win32():
    assert normalize_clang_args(["-target", "arm-arm-none-eabi"]) == [
        "-target", "arm-arm-none-eabi", "-D_WIN32"]


def test_the_last_target_decides():
    """clang honours the last --target: a project's x86 target after the build's Arm one wins."""
    args = ["--target=arm-arm-none-eabi", "--target=x86_64-pc-windows-msvc"]
    assert normalize_clang_args(args) == args
    assert normalize_clang_args(list(reversed(args)))[-1] == "-D_WIN32"


@pytest.mark.parametrize("given", [["-D_WIN32=0"], ["-D", "_WIN32"], ["-U", "_WIN32"]])
def test_any_spelling_of_win32_is_left_alone(given):
    args = ["--target=arm-none-eabi"] + given
    assert normalize_clang_args(args) == args


def test_a_longer_name_is_not_win32():
    args = ["--target=arm-none-eabi", "-D_WIN32_WINNT=0x0601"]
    assert normalize_clang_args(args) == args + ["-D_WIN32"]
