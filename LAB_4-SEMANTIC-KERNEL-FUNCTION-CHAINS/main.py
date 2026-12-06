"""Lab 4 - Automated EDA with a Semantic Kernel service wrapper and function chains.

Step 1 (setup): create a Semantic Kernel instance.
"""
from semantic_kernel import Kernel


def main():
    kernel = Kernel()
    print("Semantic Kernel is ready. Plugins registered:", list(kernel.plugins))


if __name__ == "__main__":
    main()
