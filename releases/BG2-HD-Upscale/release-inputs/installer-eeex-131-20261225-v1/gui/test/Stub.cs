using System; static class S { static void Main(string[] a){ Console.OutputEncoding=System.Text.Encoding.UTF8; var b=new BG2HDGuiBackend();
 foreach(bool c in new[]{true,false}) try { b.Install(a[0],c,new[]{0,100},c,"fr_FR","fr_FR",false,null,l=>Console.WriteLine(l.Length>300?l.Substring(0,300):l)); } catch(Exception e){Console.WriteLine("ERR "+e.Message);} } }
