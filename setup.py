from setuptools import setup

setup(
    name='paperkit',
    version='1.0.0',
    description='Small tools for pdf files',
    packages=['paperkit'],
    install_requires=['PyPDF2>=1.26.0'],
    entry_points={'console_scripts': ['paperkit = paperkit.__main__:main']},
)
