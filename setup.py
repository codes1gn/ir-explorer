from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as f:
    long_description = f.read()

setup(
    name="ir-explorer",
    version="1.0.0",
    author="codes1gn",
    description="Interactive LLVM/MLIR IR + Pass + Pipeline Visualizer",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/codes1gn/ir-explorer",
    packages=find_packages(),
    python_requires=">=3.8",
    install_requires=[],  # zero runtime deps for core
    extras_require={
        "dev": ["pytest"],
    },
    entry_points={
        "console_scripts": [
            "irx=ir_explorer.cli:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Topic :: Software Development :: Compilers",
        "Topic :: Scientific/Engineering :: Visualization",
    ],
)
