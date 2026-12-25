k() {
  if [[ ${1:-} == ns ]]; then
    if [[ $# != 2 || -z $2 || $2 == -* ]]; then
      printf 'Usage: k ns NAMESPACE\n' >&2
      return 2
    fi
    kubectl config set-context --current --namespace="$2"
  else
    kubectl "$@"
  fi
}
