" presentation_vibe for Vim 9 (untested; see docs/EDITORS.md).
" Source this from ~/.vimrc:  source /path/to/presentation_vibe/editors/vim/presentation_vibe.vim

" --- language server: yegappan/lsp (https://github.com/yegappan/lsp) -----------------
if exists('*LspAddServer')
  call LspAddServer([#{
        \ name: 'presentation_vibe',
        \ filetype: ['markdown'],
        \ path: 'conda',
        \ args: ['run', '--no-capture-output', '-n', 'presentation_vibe', 'presentation_vibe', 'lsp'],
        \ rootSearch: ['environment.yml', '.git'],
        \ }])
endif
" For prabirshrestha/vim-lsp instead:
"   au User lsp_setup call lsp#register_server(#{name: 'presentation_vibe',
"     \ cmd: ['conda', 'run', '--no-capture-output', '-n', 'presentation_vibe', 'presentation_vibe', 'lsp'],
"     \ allowlist: ['markdown']})

" --- highlighting (Vim plugins rarely use semantic tokens) ---------------------------
function! s:PresentationVibeSyntax() abort
  syntax match vibeAttrs /{\s*[A-Za-z][[:alnum:]_-]*=[^{}]*}\s*$/ containedin=ALL contains=vibeKey,vibeValue
  syntax match vibeKey /[A-Za-z][[:alnum:]_-]*\ze=/ contained
  syntax match vibeValue /=\zs\("[^"]*"\|[^ "{}]\+\)/ contained
  syntax match vibePause /^\s*\. \. \.\s*$/
  syntax match vibeColumns /^\s*|||\s*$/
  syntax match vibeNotes /^\s*>\s*\c\(notes\?\|speaker notes\?\)\s*:.*$/
  highlight default link vibeKey Identifier
  highlight default link vibeValue Constant
  highlight default link vibePause Special
  highlight default link vibeColumns Special
  highlight default link vibeNotes Comment
endfunction
augroup presentation_vibe
  autocmd!
  autocmd BufRead,BufNewFile */decks/*.md call s:PresentationVibeSyntax()
augroup END
