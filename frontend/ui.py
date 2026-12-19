"""Shared presentation components for the credential registry."""

from html import escape
from pathlib import Path

import streamlit as st


def apply_style():
    css = Path(__file__).with_name('styles.css').read_text(encoding='utf-8')
    st.markdown(f'<style>{css}</style>', unsafe_allow_html=True)


def render_sidebar(sections):
    with st.sidebar:
        st.markdown(
            '''<div class="brand"><div class="brand-mark">A<span>↗</span></div>
        <div>ACADEMIC<span>Credentials Registry</span></div></div>
        <div class="sidebar-label">WORKSPACE</div>''',
            unsafe_allow_html=True,
        )
        section = st.radio('Operation', sections, label_visibility='collapsed')
        st.markdown('<div class="sidebar-divider"></div>', unsafe_allow_html=True)
        network = 'Ethereum Sepolia'
        st.markdown(
            f'<div class="sidebar-label">ENVIRONMENT</div><div class="environment"><i></i>{network}</div>',
            unsafe_allow_html=True,
        )
        st.caption('Configured network · Connection checked on request')
        mode = 'REGISTRY WORKSPACE'
        description = 'All services are visible. Connect your authorized wallet only when signing a registry change.'
        st.markdown(
            f'<div class="sidebar-note"><span>{mode}</span><p>{description}</p></div>',
            unsafe_allow_html=True,
        )
        st.caption('Academic Credentials Registry · v3.0')
    return section


def page_heading(eyebrow, title, description, large=False):
    tag = 'h1' if large else 'h2'
    st.markdown(
        f'<div class="page-heading"><div class="eyebrow">{escape(eyebrow)}</div><{tag}>{escape(title)}</{tag}><p>{escape(description)}</p></div>',
        unsafe_allow_html=True,
    )


def hero():
    st.markdown(
        '''<div class="hero">
      <div class="hero-copy"><div class="hero-eyebrow"><span></span> TRUST, VERIFIED.</div>
      <h1>Real achievements.<br><em>Verifiable credentials.</em></h1>
      <p>A clear path from academic achievement to trusted proof.<br>Check a certificate against its blockchain record.</p>
      <div class="hero-tags"><span>◇ &nbsp; Blockchain backed</span><span>↗ &nbsp; Independently verifiable</span></div></div>
      <div class="certificate-art" aria-hidden="true"><div class="orbit orbit-one"></div><div class="orbit orbit-two"></div>
      <div class="certificate"><div class="cert-top"><span>ACADEMIC REGISTRY</span><span>◇</span></div>
      <div class="cert-heading">A mark of<br>achievement.</div><div class="cert-rule"></div><div class="cert-line"></div><div class="cert-line short"></div>
      <div class="cert-bottom"><span>REGISTERED CREDENTIAL</span><span class="seal">✧</span></div></div>
      <div class="art-label">✓ &nbsp; Proof you can trust</div></div></div>
      <div class="trust-strip"><span><b>01</b> Original document</span><span class="strip-arrow">→</span><span><b>02</b> Secure fingerprint</span><span class="strip-arrow">→</span><span><b>03</b> On-chain verification</span></div>''',
        unsafe_allow_html=True,
    )


def steps(title, items):
    rows = ''.join(
        f'<div class="guide-step"><span class="step-number">{index:02}</span><div><h4>{escape(label)}</h4><p>{escape(description)}</p></div></div>'
        for index, (label, description) in enumerate(items, 1)
    )
    st.markdown(
        f'<div class="guide"><div class="eyebrow">HOW IT WORKS</div><h3>{escape(title)}</h3>{rows}</div>',
        unsafe_allow_html=True,
    )


def note(title, description):
    st.markdown(
        f'<div class="privacy-note"><div class="note-icon">◇</div><div><h4>{escape(title)}</h4><p>{escape(description)}</p></div></div>',
        unsafe_allow_html=True,
    )
