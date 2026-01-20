"""Configuration for mutmut mutation testing.

Run with: mutmut run --paths-to-mutate=sentinel/drift/
View results: mutmut results
"""


def pre_mutation(context):
    """Filter out files that shouldn't be mutated."""
    # Skip test files
    if context.filename.startswith("tests/"):
        context.skip = True

    # Skip __init__.py files (usually just imports)
    if context.filename.endswith("__init__.py"):
        context.skip = True

    # Skip example files
    if context.filename.startswith("examples/"):
        context.skip = True

    # Skip benchmark files
    if context.filename.startswith("benchmarks/"):
        context.skip = True

    # Skip type stubs
    if context.filename.endswith(".pyi"):
        context.skip = True


def pre_mutation_ast(context):
    """Filter out specific AST nodes from mutation."""
    # Skip logging statements
    if context.current_ast_node.__class__.__name__ == "Call":
        if hasattr(context.current_ast_node.func, "attr"):
            if context.current_ast_node.func.attr in ("debug", "info", "warning", "error"):
                context.skip = True

    # Skip type annotations (they don't affect runtime behavior)
    if context.current_ast_node.__class__.__name__ == "AnnAssign":
        context.skip = True
