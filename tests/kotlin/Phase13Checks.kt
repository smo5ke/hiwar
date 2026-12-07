import com.hiwar.core.IdentityTransport
fun main(args:Array<String>){
    var count=0
    fun checkIt(name:String, block:()->Boolean){check(block()){name};println("PASS $name");count++}
    fun rejected(block:()->Unit)=try{block();false}catch(_:Exception){true}
    for(origin in listOf("http://localhost:8443","https://localhost:8443/path","https://user@localhost","https://localhost?x=1")) checkIt("reject invalid origin $origin"){rejected{IdentityTransport(origin)}}
    val client=IdentityTransport(args[0])
    checkIt("reject unapproved route"){rejected{client.request("GET","/v1/messages")}}
    checkIt("reject malformed token"){rejected{client.request("GET","/v1/auth/me","short")}}
    if(args.size>1 && args[1]=="untrusted"){
        checkIt("reject untrusted TLS certificate"){rejected{client.request("POST","/v1/auth/login",json="{\"username\":\"alice\",\"password\":\"synthetic test password\"}")}}
    } else {
        val json="{\"username\":\"kotlin_user\",\"password\":\"synthetic test password\"}"
        val r=client.request("POST","/v1/auth/register",json=json)
        checkIt("HTTPS register"){r.status==201}
        val token=Regex("\"access_token\":\"([A-Za-z0-9_-]{43})\"").find(r.body)!!.groupValues[1]
        checkIt("HTTPS account profile"){client.request("GET","/v1/auth/me",token).status==200}
        checkIt("HTTPS list sessions"){client.request("GET","/v1/auth/sessions",token).status==200}
        checkIt("HTTPS logout"){client.request("POST","/v1/auth/logout",token).status==204}
        checkIt("revoked token rejected"){client.request("GET","/v1/auth/me",token).status==401}
        checkIt("HTTPS login"){client.request("POST","/v1/auth/login",json=json).status==200}
    }
    println("$count checks passed")
}
