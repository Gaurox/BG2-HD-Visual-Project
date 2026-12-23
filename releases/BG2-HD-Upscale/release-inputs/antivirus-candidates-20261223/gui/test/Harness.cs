using System; using System.Collections.Generic; using System.Web.Script.Serialization;
static class H { static void Main(string[] a) {
 Console.OutputEncoding = System.Text.Encoding.UTF8;
 var b = new BG2HDGuiBackend(); string g = a[0];
 T("inspect", () => Console.WriteLine(new JavaScriptSerializer().Serialize(b.Inspect(g,false))));
 T("inspectUninstall", () => Console.WriteLine(new JavaScriptSerializer().Serialize(b.Inspect(g,true))));
 foreach (string l in new[]{"fr_FR","ru_RU","ko_KR"}) {
  T("install "+l, () => b.Install(g,false,new[]{0},false,"fr_FR",l,false,@"C:\absent d'ici\e x\",Console.WriteLine));
  T("uninstall "+l, () => b.Uninstall(g,false,l,Console.WriteLine)); }
} static void T(string n, Action f) { Console.WriteLine("== "+n); try { f(); } catch(Exception e) { Console.WriteLine("ERR "+e.Message); } } }
