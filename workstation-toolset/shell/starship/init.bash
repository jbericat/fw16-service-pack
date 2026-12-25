[[ $- == *i* ]] || return
export STARSHIP_CONFIG="$(dirname -- "${BASH_SOURCE[0]}")/starship.toml"
if [[ ${STARSHIP_SHELL:-} != bash ]] && command -v starship >/dev/null; then
  eval "$(starship init bash)"
fi
