import pytest
from backend.diff_extractor import extract_chunks, ExtractedChunk

# --- Test Data ---

SAMPLE_PYTHON_CODE = """
import os

class MyClass:
    def __init__(self, value):
        self.value = value

    def method_one(self):
        print("Hello")

    def method_two(self, new_value):
        # A comment
        self.value = new_value
        return self.value

def top_level_function():
    return "top level"
"""

DIFF_FOR_METHOD_TWO = """
--- a/sample.py
+++ b/sample.py
@@ -11,6 +11,7 @@

     def method_two(self, new_value):
         # A comment
-        self.value = new_value
-        return self.value
+        self.value = new_value + 1
+        print("Value updated")
+        return self.value # Return modified value
"""

UPDATED_PYTHON_CODE = """
import os

class MyClass:
    def __init__(self, value):
        self.value = value

    def method_one(self):
        print("Hello")

    def method_two(self, new_value):
        # A comment
        self.value = new_value + 1
        print("Value updated")
        return self.value # Return modified value

def top_level_function():
    return "top level"
"""

DIFF_FOR_TOP_LEVEL_FUNC = """
--- a/sample.py
+++ b/sample.py
@@ -17,4 +17,5 @@

 def top_level_function():
-    return "top level"
+    a = 1
+    return f"top level: {a}"
"""

UPDATED_TOP_LEVEL_FUNC_CODE = """
import os

class MyClass:
    def __init__(self, value):
        self.value = value

    def method_one(self):
        print("Hello")

    def method_two(self, new_value):
        # A comment
        self.value = new_value
        return self.value

def top_level_function():
    a = 1
    return f"top level: {a}"
"""

NON_PYTHON_FILE_DIFF = """
--- a/README.md
+++ b/README.md
@@ -1,3 +1,4 @@
 # My Project

 This is a sample project.
+It's now updated.
"""

NON_PYTHON_FILE_CONTENT = """
# My Project

This is a sample project.
It's now updated.
"""

PYTHON_SYNTAX_ERROR_CODE = """
def my_func():
    print("hello"
"""

PYTHON_SYNTAX_ERROR_DIFF = """
--- a/bad.py
+++ b/bad.py
@@ -1,2 +1,2 @@
 def my_func():
-    print("hello"
+    print("hello")
"""

UPDATED_SYNTAX_ERROR_CODE = """
def my_func():
    print("hello")
"""


# --- Tests ---

def test_extract_python_function_chunk():
    chunks = extract_chunks(
        file_path="sample.py",
        diff_content=DIFF_FOR_METHOD_TWO,
        new_file_content=UPDATED_PYTHON_CODE
    )
    assert len(chunks) == 1
    chunk = chunks[0]
    assert chunk.chunk_type == "function"
    assert chunk.metadata["name"] == "method_two"
    assert chunk.start_line == 11
    assert chunk.end_line == 15
    assert "def method_two(self, new_value):" in chunk.content
    assert "return self.value" in chunk.content
    assert "@@ -11,6 +11,7 @@" in chunk.diff_hunk

def test_extract_top_level_function_chunk():
    chunks = extract_chunks(
        file_path="sample.py",
        diff_content=DIFF_FOR_TOP_LEVEL_FUNC,
        new_file_content=UPDATED_TOP_LEVEL_FUNC_CODE
    )
    assert len(chunks) == 1
    chunk = chunks[0]
    assert chunk.chunk_type == "function"
    assert chunk.metadata["name"] == "top_level_function"
    assert chunk.start_line == 16
    # The end line also needs adjustment based on the sample code
    assert chunk.end_line == 18
    assert "def top_level_function():" in chunk.content

def test_extract_non_python_file_as_hunk():
    chunks = extract_chunks(
        file_path="README.md",
        diff_content=NON_PYTHON_FILE_DIFF,
        new_file_content=NON_PYTHON_FILE_CONTENT
    )
    assert len(chunks) == 1
    chunk = chunks[0]
    assert chunk.chunk_type == "context_hunk"
    assert "@@ -1,3 +1,4 @@" in chunk.content
    assert "+It's now updated." in chunk.content

def test_python_file_with_syntax_error_falls_back_to_hunk():
    chunks = extract_chunks(
        file_path="bad.py",
        diff_content=PYTHON_SYNTAX_ERROR_DIFF,
        new_file_content=PYTHON_SYNTAX_ERROR_CODE
    )
    # The AST parsing will fail, so it should fall back to hunk extraction.
    assert len(chunks) == 1
    chunk = chunks[0]
    assert chunk.chunk_type == "context_hunk"
    assert "@@ -1,2 +1,2 @@" in chunk.content

def test_no_diff_content():
    chunks = extract_chunks(
        file_path="sample.py",
        diff_content="",
        new_file_content=SAMPLE_PYTHON_CODE
    )
    assert len(chunks) == 0
