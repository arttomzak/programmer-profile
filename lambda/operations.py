import requests 

query = '''
query { 
    user(login: "arttomzak") {
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, orderBy: {field: PUSHED_AT, direction: DESC}) {
            nodes {
                name
                languages(first: 100) {
                    edges {
                        size
                        node {
                            name
                        }
                    }
                }
            }
        }
    }
}

'''

def query_repos(username, token):
    resp = requests.post("https://api.github.com/graphql",
                            json={'query': query},
                            headers={"Authorization": f"Bearer {token}"})

    print(resp.json())
    if resp.status_code != 200:
        raise Exception(f"GitHub API error: {str(resp.status_code)}")


    data = resp.json()['data']['user']['repositories']['nodes']
    print("num repos:", len(data))

    return data

def calculate_langs_loc(repos):
    res = {}

    for repo in repos:
        for edge in repo["languages"]["edges"]:
            lang = edge["node"]["name"]
            size = edge["size"]
            res[lang] = res.get(lang, 0) + (size // 35)

    return res