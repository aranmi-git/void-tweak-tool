# Void Linux Tweak Tool additions for fish (~/.config/fish/conf.d/vtt.fish)
if status is-interactive
    set -g fish_greeting
    abbr -a xi 'sudo xbps-install -S'
    abbr -a xu 'sudo xbps-install -Su'
    abbr -a xr 'sudo xbps-remove -R'
    abbr -a xs 'xbps-query -Rs'
    abbr -a xq 'xbps-query'
    abbr -a xo 'sudo xbps-remove -o'
    abbr -a xclean 'sudo xbps-remove -O'
    abbr -a svs 'sudo sv status /var/service/*'
    if command -q starship
        starship init fish | source
    end
end
