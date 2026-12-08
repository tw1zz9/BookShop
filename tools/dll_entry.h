#include <Python.h>

#define BOOKSHOP_ENTRY(symbol, target)                                    \
    __declspec(dllexport) int __cdecl symbol(PyObject *module,            \
                                              PyObject *arguments)        \
    {                                                                    \
        PyObject *entry = PyObject_GetAttrString(module, target);         \
        if (entry == NULL) {                                              \
            return -1;                                                   \
        }                                                                \
        PyObject *result = PyObject_CallObject(entry, arguments);          \
        Py_DECREF(entry);                                                \
        if (result == NULL) {                                             \
            return -1;                                                   \
        }                                                                \
        Py_DECREF(result);                                               \
        return 0;                                                        \
    }
