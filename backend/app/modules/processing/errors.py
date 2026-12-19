"""The error every processing step raises when a document can't be processed."""


class ProcessingError(Exception):
    """A document can't be processed, for a reason its owner can act on. The message is shown to them (PRC-08).

    Raise it `from` the error that caused it, if there is one: the worker keeps that error with the job,
    for whoever looks into it, but doesn't show it to the owner.
    """
