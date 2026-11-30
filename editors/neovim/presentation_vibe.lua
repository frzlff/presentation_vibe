-- presentation_vibe language server for Neovim >= 0.11 (untested; see docs/EDITORS.md).
-- Put this file in ~/.config/nvim/plugin/ (or require it from init.lua).
-- Highlighting comes from the server's semantic tokens.
vim.lsp.config('presentation_vibe', {
  cmd = { 'conda', 'run', '--no-capture-output', '-n', 'presentation_vibe', 'presentation_vibe', 'lsp' },
  filetypes = { 'markdown' },
  -- only attach to decks: <repo>/decks/**/*.md
  root_dir = function(bufnr, on_dir)
    local name = vim.api.nvim_buf_get_name(bufnr)
    if name:find('/decks/', 1, true) then
      on_dir(vim.fs.root(bufnr, { 'environment.yml', '.git' }))
    end
  end,
})
vim.lsp.enable('presentation_vibe')
