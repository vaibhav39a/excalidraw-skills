"""Deterministic extraction pipeline: scene -> Scene IR + document + crops.

This is the scripted spine of the excalidraw-extract skill: everything code can
prove, code decides. The model layer (the skill proper) sits on top for the
judgement calls the specs mark as inferred — but every fact in the body must
come from here, because a fact code derived is a fact the model cannot
hallucinate.
"""
