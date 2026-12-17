-- Keep dates visually aligned in the generated LaTeX.
function Span(el)
  if el.classes:includes("date") then
    local tex = pandoc.write(pandoc.Pandoc({pandoc.Plain(el.content)}), "latex")
    tex = tex:gsub("%s+$", "")
    return pandoc.RawInline("latex", "\\cvdate{" .. tex .. "}")
  end
end

-- Reserve space before sections and entries, so a heading is not left alone
-- at the foot of a PDF page. Long entries may still flow across pages.
function Div(el)
  if el.classes:includes("cv-section") then
    el.content:insert(1, pandoc.RawBlock("latex", "\\Needspace{4\\baselineskip}"))
    return el
  elseif el.classes:includes("entry") then
    local lines = (#el.content > 1) and 4 or 2
    el.content:insert(1, pandoc.RawBlock("latex", "\\Needspace{" .. lines .. "\\baselineskip}"))
    return el
  end
end
