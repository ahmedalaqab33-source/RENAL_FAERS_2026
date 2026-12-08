# Recreate the original repository banner using base R only.
# Run from the repository root with Rscript scripts/visualization/render_research_banner.R
out <- file.path("docs", "assets", "renal-faers-research-banner.svg")
dir.create(dirname(out), recursive = TRUE, showWarnings = FALSE)
svg <- c(
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1440 360" role="img" aria-labelledby="title desc">',
  '<title id="title">RENAL-FAERS research banner</title><desc id="desc">Computational pharmacovigilance and reproducible research documentation.</desc>',
  '<defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#102A43"/><stop offset="1" stop-color="#173F5F"/></linearGradient><linearGradient id="ln"><stop stop-color="#00A5D5"/><stop offset="1" stop-color="#008F83"/></linearGradient></defs>',
  '<rect width="1440" height="360" rx="26" fill="url(#bg)"/><path d="M850 0h590v360h-445c-55-78-22-121 20-165 50-55 15-132-165-195z" fill="#1F5777" opacity=".6"/>',
  '<g fill="none" stroke="url(#ln)" stroke-width="3"><path d="M970 72h110l65 65h145M970 72l45 115h145l85 62h85M1080 72v65h65v50h145l55 50M1015 187l-38 82h145l63-82"/></g>',
  '<g fill="#D9F3F1" stroke="#52C7C0" stroke-width="3"><circle cx="970" cy="72" r="10"/><circle cx="1080" cy="72" r="10"/><circle cx="1145" cy="137" r="10"/><circle cx="1290" cy="137" r="10"/><circle cx="1015" cy="187" r="10"/><circle cx="1290" cy="249" r="10"/><circle cx="977" cy="269" r="10"/><circle cx="1122" cy="269" r="10"/></g>',
  '<rect x="72" y="62" width="8" height="218" rx="4" fill="#00A5D5"/>',
  '<text x="112" y="124" fill="#fff" font-family="Arial,sans-serif" font-size="28" font-weight="700" letter-spacing="4">RENAL-FAERS</text>',
  '<text x="112" y="190" fill="#fff" font-family="Arial,sans-serif" font-size="42" font-weight="700">Computational Pharmacovigilance</text>',
  '<text x="112" y="244" fill="#BFE9E6" font-family="Arial,sans-serif" font-size="24">Reproducible methods. Transparent evidence. Careful interpretation.</text>',
  '<text x="112" y="292" fill="#9CB3C5" font-family="Arial,sans-serif" font-size="15" letter-spacing="2">PUBLIC SOFTWARE | SYNTHETIC VALIDATION | RESEARCH DOCUMENTATION</text>',
  '</svg>'
)
writeLines(svg, out, useBytes = TRUE)
message("Wrote ", normalizePath(out, winslash = "/", mustWork = TRUE))
