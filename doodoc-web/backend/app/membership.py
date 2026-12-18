"""Membership tier resolution.

Until Stripe billing and sign-in are wired, every visitor is 'free'. Paid lessons therefore stay locked
(fail closed). Replace get_tier with a lookup of the verified Stripe subscription for the session.
"""
from fastapi import Request


def get_tier(request: Request) -> str:
    return "free"
