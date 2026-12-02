# Void Linux Tweak Tool additions for bash — loaded from ~/.bashrc
# Remove the "void-tweak-tool" line in ~/.bashrc to turn this off.

[[ $- != *i* ]] && return

HISTSIZE=10000
HISTFILESIZE=20000
HISTCONTROL=ignoreboth:erasedups
shopt -s histappend checkwinsize autocd 2>/dev/null

alias ls='ls --color=auto'
alias ll='ls -lh'
alias la='ls -lAh'
alias grep='grep --color=auto'
# xbps shortcuts
alias xi='sudo xbps-install -S'
alias xu='sudo xbps-install -Su'
alias xr='sudo xbps-remove -R'
alias xs='xbps-query -Rs'
alias xq='xbps-query'
alias xo='sudo xbps-remove -o'
alias xclean='sudo xbps-remove -O'
# runit shortcuts: svs = status of all enabled services
alias svs='sudo sv status /var/service/*'

[ -r /usr/share/bash-completion/bash_completion ] && . /usr/share/bash-completion/bash_completion

if command -v starship >/dev/null; then
    eval "$(starship init bash)"
else
    PS1='\[\e[32m\]\u@\h\[\e[0m\] \[\e[34m\]\w\[\e[0m\] \$ '
fi
