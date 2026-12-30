import ast
import os
import subprocess
import sys

import uncompyle6

PYC_ORIG_SUFFIX = "_ORIG"


class TrailingReturnRemover(ast.NodeTransformer):

    def _strip_trailing_return(self, body):
        if body and isinstance(body[-1], ast.Return):
            val = body[-1].value
            if val is None or (isinstance(val, ast.Constant) and val.value is None):
                body.pop()
        return body

    def visit_FunctionDef(self, node):
        self.generic_visit(node)
        node.body = self._strip_trailing_return(node.body)
        return node

    def visit_AsyncFunctionDef(self, node):
        self.generic_visit(node)
        node.body = self._strip_trailing_return(node.body)
        return node

    def visit_Module(self, node):
        self.generic_visit(node)
        node.body = self._strip_trailing_return(node.body)
        return node


def main():
    for pyc_path in sys.argv[1:]:
        pyc_path_splitext = os.path.splitext(pyc_path)
        if pyc_path_splitext[1] != ".pyc" or not os.path.exists(pyc_path):
            print("Skipped: {}".format(pyc_path))
            continue

        # Remove ORIGINAL suffix from bytecode if exist, then uncompile
        pyc_is_orig = pyc_path_splitext[0].endswith(PYC_ORIG_SUFFIX)
        if pyc_is_orig:
            py_path = pyc_path_splitext[0][:-len(PYC_ORIG_SUFFIX)] + ".py"
        else:
            py_path = pyc_path_splitext[0] + ".py"
        print("Python path: {}".format(py_path))
        with open(py_path, "w", encoding="utf-8") as out_file:
            uncompyle6.decompile_file(pyc_path, out_file)

        # Remove new Python file also prefixed with
        if pyc_is_orig:
            stray_py_path = pyc_path_splitext[0] + ".py"
            if os.path.exists(stray_py_path) and os.path.getsize(stray_py_path) == 0:
                print("Removing: {}".format(stray_py_path))
                os.remove(stray_py_path)

        result = subprocess.run(
            ["2to3", "-w", "-n", py_path],
            shell=True,
            capture_output=True,
            text=True
        )
        print("2to3 conversion {}: {}".format("SUCCEEDED" if result.returncode == 0 else "FAILED", py_path))

        # Remove uncompyle6 output's trailing return
        try:
            with open(py_path, "r", encoding="utf-8") as f:
                py_tree = ast.parse(f.read())
            py_tree_cleaned = TrailingReturnRemover().visit(py_tree)
            ast.fix_missing_locations(py_tree_cleaned)
            with open(py_path, "w", encoding="utf-8") as out_file:
                out_file.write(ast.unparse(py_tree_cleaned))
        except Exception as e:
            print("Error parsing: {}".format(e))
            continue

        # Rename bytecode file with ORIGINAL suffix
        if not pyc_is_orig:
            pyc_ren = pyc_path_splitext[0] + PYC_ORIG_SUFFIX + ".pyc"
            os.rename(pyc_path, pyc_ren)


if __name__ == '__main__':
    main()
