# -*- coding: utf-8 -*-
"""
Top-level standard library module names for Python 2.7 and 3.x, used to
group imports on Pythons without sys.stdlib_module_names (before 3.10).
Generated; includes modules removed in recent Python 3 releases and the
Python 2-only ones.
"""

STDLIB = frozenset("""
__builtin__ abc aifc annotationlib antigravity anydbm argparse array ast
asynchat asyncio asyncore atexit audioop base64 BaseHTTPServer Bastion bdb
binascii binhex bisect builtins bz2 calendar Canvas cgi CGIHTTPServer cgitb
chunk cmath cmd code codecs codeop collections colorsys commands compileall
compiler compression concurrent ConfigParser configparser contextlib
contextvars Cookie cookielib copy copy_reg copyreg cPickle cProfile crypt
cStringIO csv ctypes curses dataclasses datetime dbhash dbm decimal Dialog
difflib dircache dis distutils dl doctest DocXMLRPCServer dumbdbm
dummy_thread dummy_threading email encodings ensurepip enum errno
exceptions faulthandler fcntl filecmp FileDialog fileinput fnmatch
formatter fpformat fractions ftplib functools future_builtins gc gdbm
genericpath getopt getpass gettext glob graphlib grp gzip hashlib heapq
hmac hotshot html htmlentitydefs htmllib HTMLParser http httplib idlelib
ihooks imaplib imghdr imp importlib imputil inspect io ipaddress itertools
json keyword lib2to3 linecache locale logging lzma macpath mailbox mailcap
markupbase marshal math md5 mhlib mimetools mimetypes MimeWriter mimify
mmap modulefinder msilib msvcrt multifile multiprocessing mutex netrc new
nis nntplib nt ntpath nturl2path numbers opcode operator optparse os
ossaudiodev parser pathlib pdb pickle pickletools pipes pkgutil platform
plistlib popen2 poplib posix posixfile posixpath pprint profile pstats pty
pwd py_compile pyclbr pydoc pydoc_data pyexpat Queue queue quopri random re
readline repr reprlib resource rexec rfc822 rlcompleter robotparser runpy
sched ScrolledText secrets select selectors sets sgmllib sha shelve shlex
shutil signal SimpleDialog SimpleHTTPServer SimpleXMLRPCServer site smtpd
smtplib sndhdr socket SocketServer socketserver spwd sqlite3 sre_compile
sre_constants sre_parse ssl stat statistics statvfs string StringIO
stringprep struct subprocess sunau symbol symtable sys sysconfig syslog
tabnanny tarfile telnetlib tempfile termios textwrap this thread threading
time timeit Tix tkColorChooser tkCommonDialog tkFileDialog tkFont tkinter
Tkinter tkMessageBox tkSimpleDialog token tokenize tomllib trace traceback
tracemalloc ttk tty turtle turtledemo types typing unicodedata unittest
urllib urllib2 urlparse user UserDict UserList UserString uu uuid venv
warnings wave weakref webbrowser whichdb winreg winsound wsgiref xdrlib xml
xmlrpc xmlrpclib zipapp zipfile zipimport zlib zoneinfo
""".split())
